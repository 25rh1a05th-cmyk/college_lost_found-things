
from ai.matching import compare_items

lost = {
    "item_name": "Water Bottle",
    "category": "Bottle",
    "description": "Blue colour plastic bottle"
}

found = {
    "item_name": "Blue Bottle",
    "category": "Bottle",
    "description": "Blue colour water bottle"
}

score = compare_items(lost, found)

print("Similarity Score:", score)
from PIL import Image
import io
from ai.image_matching import compare_images


def create_test_image(color):
    image = Image.new("RGB", (100, 100), color)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


image1 = create_test_image("blue")
image2 = create_test_image("blue")

score = compare_images(image1, image2)

print("Image Similarity Score:", score, "%")