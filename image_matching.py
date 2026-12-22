
from PIL import Image, ImageChops
import io


def compare_images(image1, image2):
    """
    Compare two uploaded images.
    Returns a visual similarity score (0-100).
    """

    if not image1 or not image2:
        return 0.0

    try:
        img1 = Image.open(io.BytesIO(image1)).convert("RGB")
        img2 = Image.open(io.BytesIO(image2)).convert("RGB")

        # Resize both images to the same dimensions
        size = (128, 128)
        img1 = img1.resize(size)
        img2 = img2.resize(size)

        # Calculate pixel difference
        difference = ImageChops.difference(img1, img2)

        histogram = difference.histogram()
        total_pixels = size[0] * size[1] * 3

        mean_difference = sum(
            value * (index % 256)
            for index, value in enumerate(histogram)
        ) / total_pixels

        similarity = max(0, 100 - (mean_difference / 255 * 100))

        return round(similarity, 2)

    except Exception as error:
        print("Image comparison error:", error)
        return 0.0
