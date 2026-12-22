
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from database.connection import get_connection
from ai.image_matching import compare_images


def compare_items(lost_item, found_item):

    lost_text = " ".join([
        str(lost_item["item_name"] or ""),
        str(lost_item["category"] or ""),
        str(lost_item["description"] or "")
    ])

    found_text = " ".join([
        str(found_item["item_name"] or ""),
        str(found_item["category"] or ""),
        str(found_item["description"] or "")
    ])

    try:
        vectorizer = TfidfVectorizer()

        vectors = vectorizer.fit_transform([
            lost_text,
            found_text
        ])

        score = cosine_similarity(
            vectors[0:1],
            vectors[1:2]
        )[0][0]

        return round(float(score) * 100, 2)

    except ValueError:
        return 0.0


def find_matching_items():

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT *
        FROM items
        WHERE LOWER(status) = 'approved'
    """)

    approved_items = [dict(row) for row in cursor.fetchall()]
    conn.close()

    lost_items = [
        item for item in approved_items
        if item["item_type"].lower() == "lost"
    ]

    found_items = [
        item for item in approved_items
        if item["item_type"].lower() == "found"
    ]

    matches = []

    for lost in lost_items:
        for found in found_items:

            text_score = compare_items(lost, found)

            lost_image = lost.get("image")
            found_image = found.get("image")

            if lost_image and found_image:

                image_score = compare_images(
                    lost_image,
                    found_image
                )

                final_score = (
                    text_score * 0.5 +
                    image_score * 0.5
                )

            else:
                image_score = None
                final_score = text_score

            if final_score >= 50:

                matches.append({
                    "lost_id": lost["id"],
                    "found_id": found["id"],
                    "lost_item": lost["item_name"],
                    "found_item": found["item_name"],
                    "owner_email": lost["user_email"],
                    "text_score": text_score,
                    "image_score": image_score,
                    "match_score": round(final_score, 2)
                })

    return matches
