"""UC12: Recipe video demonstrations."""

import re
import json
from urllib.request import urlopen
from urllib.parse import urlencode
from functools import lru_cache
from time import monotonic
from flask import current_app
from urllib.parse import urlparse, parse_qs

from flask import Blueprint, g, render_template, request

from accounts import login_required
from db import execute, fetch_all, fetch_one, get_db
from validation import payload, text

recipe_videos = Blueprint("recipe_videos", __name__)

CATEGORIES = ("breakfast", "lunch", "dinner", "snack")


def user_id():
    return g.user["user_id"]


def youtube_id(value):
    if not isinstance(value, str):
        raise ValueError("Enter a YouTube video URL")

    value = value.strip()

    if re.fullmatch(r"[A-Za-z0-9_-]{11}", value):
        return value

    parsed = urlparse(value)

    if parsed.scheme != "https":
        raise ValueError("Use a valid HTTPS YouTube URL")

    host = (parsed.hostname or "").lower()

    video_id = None

    if host in ("youtube.com", "www.youtube.com"):
        if parsed.path == "/watch":
            video_id = parse_qs(parsed.query).get("v", [None])[0]
        elif parsed.path.startswith("/shorts/"):
            video_id = parsed.path.split("/")[2]
        elif parsed.path.startswith("/embed/"):
            video_id = parsed.path.split("/")[2]

    elif host in ("youtu.be", "www.youtu.be"):
        video_id = parsed.path.strip("/")

    if not video_id or not re.fullmatch(
        r"[A-Za-z0-9_-]{11}", video_id
    ):
        raise ValueError("Enter a valid YouTube video URL")

    return video_id


def positive_int(data, key, maximum):
    value = data.get(key)

    if (
        isinstance(value, bool)
        or not isinstance(value, (str, int))
        or not re.fullmatch(r"[0-9]+", str(value))
    ):
        raise ValueError(f"Enter a valid {key.replace('_', ' ')}")

    value = int(value)

    if not 1 <= value <= maximum:
        raise ValueError(
            f"{key.replace('_', ' ').capitalize()} must "
            f"be between 1 and {maximum}"
        )

    return value


def validate_recipe(data):
    title = text(data, "title", 150)
    description = text(
        data, "description", 1000, required=False
    )
    ingredients = text(data, "ingredients", 10000)
    instructions = text(data, "instructions", 20000)

    category = data.get("category")
    if category not in CATEGORIES:
        raise ValueError("Choose a valid recipe category")

    video_id = youtube_id(data.get("video_url"))
    minutes = positive_int(data, "preparation_minutes", 1440)
    servings = positive_int(data, "servings", 100)

    return (
        title,
        description,
        ingredients,
        instructions,
        video_id,
        minutes,
        servings,
        category,
    )


def read_recipes(search="", category=""):
    search_pattern = "%" + search + "%"

    return fetch_all(
        """
        SELECT
            r.recipe_id,
            r.created_by,
            r.title,
            r.description,
            r.ingredients,
            r.instructions,
            r.youtube_video_id,
            r.preparation_minutes,
            r.servings,
            r.category,
            r.created_at,
            u.first_name,
            u.last_name,
            EXISTS (
                SELECT 1
                FROM saved_video_recipes s
                WHERE s.recipe_id = r.recipe_id
                  AND s.user_id = %s
            ) AS is_saved
        FROM video_recipes r
        JOIN users u ON u.user_id = r.created_by
        WHERE (
            %s = ''
            OR r.title LIKE %s
            OR r.ingredients LIKE %s
            OR r.description LIKE %s
        )
          AND (%s = '' OR r.category = %s)
        ORDER BY r.created_at DESC, r.recipe_id DESC
        LIMIT 100
        """,
        (
            user_id(),
            search,
            search_pattern,
            search_pattern,
            search_pattern,
            category,
            category,
        ),
    )



@lru_cache(maxsize=128)
def catalog_request(endpoint, query, bucket):
    url = "https://www.themealdb.com/api/json/v1/1/" + endpoint + "?" + urlencode(query)
    with urlopen(url, timeout=5) as response:
        return json.loads(response.read(2_000_000)).get("meals") or []


def catalog_meal(row):
    try:
        video = youtube_id(row.get("strYoutube"))
    except ValueError:
        return None
    category = (row.get("strCategory") or "").lower()
    category = "breakfast" if category == "breakfast" else "snack" if category in ("dessert", "starter", "side") else "dinner"
    ingredients = []
    for i in range(1, 21):
        name = (row.get(f"strIngredient{i}") or "").strip()
        if name:
            ingredients.append(((row.get(f"strMeasure{i}") or "").strip() + " " + name).strip())
    return dict(external_id=str(row["idMeal"]), title=row["strMeal"], category=category,
                ingredients="\n".join(ingredients), instructions=row.get("strInstructions") or "",
                youtube_video_id=video, description="Recipe from TheMealDB")


def discover(search, category):
    from concurrent.futures import ThreadPoolExecutor
    from collections import Counter
    bucket = int(monotonic() // 600)
    terms = [search] if search else {
        "breakfast": ["oat", "breakfast", "egg", "pancake", "porridge"],
        "snack": ["hummus", "salad", "fruit", "tabbouleh"],
        "lunch": ["lentil", "chickpea", "salad", "tofu", "bean", "soup"],
        "dinner": ["dal", "salmon", "tofu", "vegetable", "bean", "couscous", "chicken"],
    }.get(category, ["dal", "chickpea", "salmon", "tofu", "bean", "vegetable", "miso", "couscous", "lentil", "oat", "rice", "chicken"])

    def load(term):
        try:
            return catalog_request("search.php", (("s", term),), bucket), None
        except (OSError, ValueError, KeyError) as exc:
            return [], exc

    with ThreadPoolExecutor(max_workers=6) as pool:
        batches = list(pool.map(load, terms))
    if all(error is not None for _, error in batches):
        raise batches[0][1]
    groups = []
    for rows, _ in batches:
        group = []
        for row in rows:
            meal = catalog_meal(row)
            if not meal:
                continue
            if category == "lunch" and meal["category"] == "dinner":
                meal["category"] = "lunch"
            if category and meal["category"] != category:
                continue
            meal["cuisine"] = (row.get("strArea") or "").strip()
            group.append(meal)
        groups.append(group)
    results = {}
    cuisines = Counter()
    chicken_count = 0
    # Round-robin across search terms, with cuisine and chicken caps on discovery only.
    for index in range(max((len(group) for group in groups), default=0)):
        for group in groups:
            if index >= len(group):
                continue
            meal = group[index]
            key = meal["external_id"]
            if key in results:
                continue
            cuisine = meal["cuisine"]
            chicken = bool(re.search(r"\bchicken\b", meal["title"] + " " + meal["ingredients"], re.I))
            if not search and ((chicken and chicken_count >= 2) or (cuisine and cuisines[cuisine] >= 3)):
                continue
            results[key] = meal
            cuisines[cuisine] += 1
            chicken_count += int(chicken)
            if len(results) >= 18:
                return list(results.values())
    return list(results.values())


@recipe_videos.post("/recipes/discover/<int:external_id>/save")
@login_required()
def save_discovered(external_id):
    try:
        rows = catalog_request("lookup.php", (("i", str(external_id)),), int(monotonic() // 600))
        meal = catalog_meal(rows[0]) if rows else None
    except (OSError, ValueError, KeyError):
        return {"error": "Recipe provider unavailable. Please retry."}, 503
    if not meal or not meal["ingredients"] or not meal["instructions"]:
        return {"error": "Recipe unavailable"}, 404
    existing = fetch_one("SELECT recipe_id FROM video_recipes WHERE youtube_video_id = %s AND title = %s ORDER BY recipe_id LIMIT 1", (meal["youtube_video_id"], meal["title"]))
    if existing:
        recipe_id = existing["recipe_id"]
    else:
        recipe_id, _ = execute("""INSERT INTO video_recipes (created_by,title,description,ingredients,instructions,youtube_video_id,preparation_minutes,servings,category) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""", (user_id(), meal["title"][:150], "Imported from TheMealDB; preparation time and servings not supplied by source.", meal["ingredients"], meal["instructions"], meal["youtube_video_id"], 1, 1, meal["category"]))
    return save_recipe(recipe_id)


@recipe_videos.get("/recipes")
@login_required(html=True)
def recipes_page():
    search = request.args.get("q", "").strip()[:80]
    category = request.args.get("category", "")

    if category not in ("",) + CATEGORIES:
        category = ""

    discovered, catalog_error = [], False
    try:
        discovered = discover(search, category)
    except (OSError, ValueError, KeyError):
        current_app.logger.warning("Recipe catalog unavailable")
        catalog_error = True
    return render_template(
        "recipe_videos.html",
        discovered=discovered, catalog_error=catalog_error,
        recipes=read_recipes(search, category),
        search=search,
        category=category,
        categories=CATEGORIES,
        current_user_id=user_id(),
    )


@recipe_videos.post("/recipes")
@login_required()
def create_recipe():
    values = validate_recipe(payload())

    execute(
        """
        INSERT INTO video_recipes (
            created_by, title, description,
            ingredients, instructions,
            youtube_video_id,
            preparation_minutes, servings, category
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (user_id(),) + values,
    )

    get_db().commit()

    return {"message": "Recipe video added."}, 201


@recipe_videos.put("/recipes/<int:recipe_id>")
@login_required()
def update_recipe(recipe_id):
    values = validate_recipe(payload())

    _, changed = execute(
        """
        UPDATE video_recipes
        SET title = %s,
            description = %s,
            ingredients = %s,
            instructions = %s,
            youtube_video_id = %s,
            preparation_minutes = %s,
            servings = %s,
            category = %s
        WHERE recipe_id = %s
          AND created_by = %s
        """,
        values + (recipe_id, user_id()),
    )

    if not changed:
        row = fetch_one(
            """
            SELECT recipe_id FROM video_recipes
            WHERE recipe_id = %s AND created_by = %s
            """,
            (recipe_id, user_id()),
        )
        if not row:
            return {"error": "Recipe not found"}, 404

    get_db().commit()

    return {"message": "Recipe updated."}


@recipe_videos.delete("/recipes/<int:recipe_id>")
@login_required()
def delete_recipe(recipe_id):
    _, changed = execute(
        """
        DELETE FROM video_recipes
        WHERE recipe_id = %s AND created_by = %s
        """,
        (recipe_id, user_id()),
    )

    if not changed:
        return {"error": "Recipe not found"}, 404

    get_db().commit()

    return {"message": "Recipe deleted."}


@recipe_videos.post("/recipes/<int:recipe_id>/save")
@login_required()
def save_recipe(recipe_id):
    recipe = fetch_one(
        "SELECT recipe_id FROM video_recipes WHERE recipe_id = %s",
        (recipe_id,),
    )

    if not recipe:
        return {"error": "Recipe not found"}, 404

    execute(
        """
        INSERT IGNORE INTO saved_video_recipes
            (user_id, recipe_id)
        VALUES (%s, %s)
        """,
        (user_id(), recipe_id),
    )

    get_db().commit()

    return {"message": "Recipe saved."}


@recipe_videos.delete("/recipes/<int:recipe_id>/save")
@login_required()
def unsave_recipe(recipe_id):
    execute(
        """
        DELETE FROM saved_video_recipes
        WHERE user_id = %s AND recipe_id = %s
        """,
        (user_id(), recipe_id),
    )

    get_db().commit()

    return {"message": "Recipe removed from saved list."}


@recipe_videos.get("/recipes/saved")
@login_required(html=True)
def saved_recipes_page():
    recipes = fetch_all(
        """
        SELECT r.recipe_id, r.title, r.category,
               r.youtube_video_id, r.preparation_minutes
        FROM saved_video_recipes s
        JOIN video_recipes r ON r.recipe_id = s.recipe_id
        WHERE s.user_id = %s
        ORDER BY s.saved_at DESC
        """,
        (user_id(),),
    )

    return render_template(
        "saved_recipes.html",
        recipes=recipes,
    )