import cv2
import numpy as np
import matplotlib.pyplot as plt
import os

# Create 'images' directory if it doesn't exist
output_dir = "images"
if not os.path.exists(output_dir):
    os.makedirs(output_dir)

# Function to crop the image using an interactive ROI selection
def crop_to_user_defined_region(image):
    """
    Allows the user to interactively select the cropping region of the image.
    The user clicks and drags to create a rectangular selection.
    """
    # Display the image with custom grid
    img_with_grid = add_custom_grid(image)
    roi = cv2.selectROI("Select Region", img_with_grid, fromCenter=False, showCrosshair=True)
    cv2.destroyWindow("Select Region")  # Close the window after the selection
    # Crop the image using the selected ROI
    x_min, y_min, w, h = roi
    cropped = image[y_min:y_min + h, x_min:x_min + w]
    return cropped

# Function to add a custom grid to the image before selection
def add_custom_grid(image, grid_color=(255, 0, 0), thickness=1, grid_size=50):
    """
    Adds a custom grid to the image with the specified color, thickness, and grid size.
    """
    img_with_grid = image.copy()
    height, width = img_with_grid.shape

    # Draw horizontal lines
    for y in range(0, height, grid_size):
        cv2.line(img_with_grid, (0, y), (width, y), grid_color, thickness)

    # Draw vertical lines
    for x in range(0, width, grid_size):
        cv2.line(img_with_grid, (x, 0), (x, height), grid_color, thickness)

    return img_with_grid

# Function to resize the image content while maintaining aspect ratio and adding padding
def resize_with_padding(image, target_size=256):
    """
    Resizes an image to the target size while maintaining the aspect ratio and padding.
    """
    h, w = image.shape
    scale = target_size / max(h, w)  # Scale based on the larger dimension
    new_w, new_h = int(w * scale), int(h * scale)
    resized = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_AREA)

    # Add padding to make the image square if needed
    delta_w = target_size - new_w
    delta_h = target_size - new_h
    top, bottom = delta_h // 2, delta_h - (delta_h // 2)
    left, right = delta_w // 2, delta_w - (delta_w // 2)
    padded = cv2.copyMakeBorder(resized, top, bottom, left, right, cv2.BORDER_CONSTANT, value=0)
    return padded

# Function to compute shape similarity using cv2.matchShapes
def compare_shapes(image1, image2):
    """
    Compares two images by extracting contours and using cv2.matchShapes.
    """
    contours1, _ = cv2.findContours(image1, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours2, _ = cv2.findContours(image2, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    # Use matchShapes to compare contours
    similarity = cv2.matchShapes(contours1[0], contours2[0], cv2.CONTOURS_MATCH_I1, 0.0)
    return similarity  

# Function to preprocess an image
def preprocess_image(image_path):
    """
    Preprocesses the image:
    1. Converts to grayscale.
    2. Crops to user-defined content using ROI.
    3. Resizes dynamically with padding.
    4. Normalizes pixel intensity.
    """
    img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
    if img is None:
        print(f"Error: Could not read image at {image_path}")
        return None, None, None
    cropped = crop_to_user_defined_region(img)  # Crop based on user input
    resized = resize_with_padding(cropped)  # Resize with padding
    normalized = cv2.equalizeHist(resized)  # Enhance contrast
    return normalized, img, cropped  # Return images for visualization

# Function to overlay two images with transparency
def overlay_images(img1, img2, alpha=0.5):
    """
    Overlays two images with transparency.
    """
    return cv2.addWeighted(img1, alpha, img2, alpha, 0)

# Function to visualize the comparison of two images with similarity percentage
def visualize_comparison(original1, cropped1, final1, original2, cropped2, final2, similarity_percentage):
    """
    Visualizes the comparison of the preprocessing steps for two images and overlays them.
    """
    # Overlay the final resized images
    overlay = overlay_images(final1, final2, alpha=0.5)

    # Plotting side-by-side for comparison
    fig, axs = plt.subplots(3, 2, figsize=(12, 16))
    fig.suptitle("Preprocessing and Comparison of Both Images", fontsize=16)

    # First image
    axs[0, 0].imshow(original1, cmap='gray')
    axs[0, 0].set_title("Original Image 1")
    axs[0, 0].axis('off')

    axs[1, 0].imshow(cropped1, cmap='gray')
    axs[1, 0].set_title("Cropped Content 1")
    axs[1, 0].axis('off')

    axs[2, 0].imshow(final1, cmap='gray')
    axs[2, 0].set_title("Resized with Padding 1")
    axs[2, 0].axis('off')

    # Second image
    axs[0, 1].imshow(original2, cmap='gray')
    axs[0, 1].set_title("Original Image 2")
    axs[0, 1].axis('off')

    axs[1, 1].imshow(cropped2, cmap='gray')
    axs[1, 1].set_title("Cropped Content 2")
    axs[1, 1].axis('off')

    axs[2, 1].imshow(final2, cmap='gray')
    axs[2, 1].set_title("Resized with Padding 2")
    axs[2, 1].axis('off')

    # Overlay comparison of the resized images
    plt.figure(figsize=(8, 6))
    plt.title(f"Overlay Comparison (Alpha Blended)\nShape Similarity: {similarity_percentage:.2f}%", fontsize=16)
    plt.imshow(overlay, cmap='gray')
    plt.axis('off')
    plt.show()

    # Save the overlay comparison image
    cv2.imwrite(f"{output_dir}/overlay_comparison.png", overlay.astype(np.uint8))

# Main execution
if __name__ == "__main__":
    # Paths to your images
    img1_path = "/Users/alessio/Downloads/1.png"  # Replace with the path to your first image
    img2_path = "/Users/alessio/Downloads/2.png"  # Replace with the path to your second image

    # Process both images using the interactive cropping method
    final_img1, original_img1, cropped_img1 = preprocess_image(img1_path)
    final_img2, original_img2, cropped_img2 = preprocess_image(img2_path)

    # Ensure images were loaded correctly
    if final_img1 is not None and final_img2 is not None:
        # Compare shapes between the two images using matchShapes
        shape_similarity = compare_shapes(cropped_img1, cropped_img2)

        # Convert the shape similarity to a percentage 
        similarity_percentage = (1 - shape_similarity) * 100

        # Visualize the comparison and overlay with similarity percentage
        visualize_comparison(original_img1, cropped_img1, final_img1,
                             original_img2, cropped_img2, final_img2,
                             similarity_percentage)
        

        # Save the images for reference
        cv2.imwrite(f"{output_dir}/original1.png", original_img1)
        cv2.imwrite(f"{output_dir}/cropped1.png", cropped_img1)
        cv2.imwrite(f"{output_dir}/resized1.png", final_img1)
        cv2.imwrite(f"{output_dir}/original2.png", original_img2)
        cv2.imwrite(f"{output_dir}/cropped2.png", cropped_img2)
        cv2.imwrite(f"{output_dir}/resized2.png", final_img2)
