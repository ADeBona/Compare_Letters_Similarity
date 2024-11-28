# 📝 Handwriting Similarity Detector

This project compares the similarity between two handwritten text samples using **interactive image preprocessing**, **contour-based shape analysis**, and **visual overlay comparison**. It provides a **similarity score** that quantifies how closely the two samples match.

---

## 📜 Why This Tool Matters

Handwriting analysis plays a critical role in the study of ancient manuscripts and historical documents. Identifying the copyist or scribe behind a text can provide valuable insights into its provenance, authenticity, and historical context. Determining whether different manuscripts were produced by the same hand can help confirm or challenge hypotheses about their origins, authorship, and transmission through time.
This tool offers a systematic, computer-aided approach to quantifying handwriting similarities, supplementing traditional paleographic methods and providing researchers with objective evidence in their comparative analyses.

---

## 🚀 Features

- **Interactive Cropping**: Users can manually define the region of interest (ROI) in the handwritten text.
- **Dynamic Resizing**: Images are resized to a square while maintaining their aspect ratio, ensuring uniform comparison.
- **Shape Similarity Measurement**: Compares shapes using OpenCV’s `matchShapes()` function.
- **Visual Feedback**: Displays side-by-side comparisons of the original, cropped, and resized images, along with an overlay.

---

## 🛠️ Installation

Clone the repository and install the required dependencies:

```bash
git clone https://github.com/your_username/handwriting-similarity.git
cd handwriting-similarity
pip install -r requirements.txt
```

**Dependencies:**
- `opencv-python`
- `numpy`
- `matplotlib`
- `scipy`

---

## 🖼️ Example Workflow

### **1. Preprocessing Steps**

Below is an example of the preprocessing steps applied to two handwritten text samples.

| **Original Image 1**            | **Cropped Content 1**             | **Resized Image 1**             |
|----------------------------------|-----------------------------------|---------------------------------|
| ![Original Image 1](images/original1.png) | ![Cropped Image 1](images/cropped1.png) | ![Resized Image 1](images/resized1.png) |

| **Original Image 2**            | **Cropped Content 2**             | **Resized Image 2**             |
|----------------------------------|-----------------------------------|---------------------------------|
| ![Original Image 2](images/original2.png) | ![Cropped Image 2](images/cropped2.png) | ![Resized Image 2](images/resized2.png) |

---

### **2. Overlay Comparison**

The final comparison overlays the two preprocessed images with alpha blending to visually highlight their similarities.

| **Overlay Comparison** | **Shape Similarity: 87.65%** |
|------------------------|------------------------------|
| ![Overlay Comparison](images/overlay_comparison.png) | *Higher shape similarity scores indicate higher similarity.* |

---

## 🧑‍💻 Usage

1. Place your handwritten text samples in the project directory.
2. Edit the script to specify the paths to your images:
    ```python
    img1_path = "path_to_your_image_1.png"
    img2_path = "path_to_your_image_2.png"
    ```
3. Run the script:
    ```bash
    python compare_handwriting.py
    ```
4. The script will output the similarity score as a percentage and display a visual comparison.

---

## 📚 How It Works

### **1. Interactive Cropping**
- Users are prompted to select the region of interest (ROI) for each image using an interactive window with a grid overlay for precision.
  
```python
roi = cv2.selectROI("Select Region", img_with_grid, fromCenter=False, showCrosshair=True)
```

### **2. Resizing and Padding**
- The cropped image is resized to a 256x256 square while maintaining its aspect ratio. Padding is added to fill any gaps.
  
```python
resized = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_AREA)
padded = cv2.copyMakeBorder(resized, top, bottom, left, right, cv2.BORDER_CONSTANT, value=0)
```

### **3. Shape Similarity Calculation**
- Contours are extracted, and shape similarity is calculated using `cv2.matchShapes()`.

```python
similarity = cv2.matchShapes(contours1[0], contours2[0], cv2.CONTOURS_MATCH_I1, 0.0)
similarity_percentage = (1 - similarity) * 100
```

### **4. Visualization**
- The images are displayed side by side and as an overlay with alpha blending for intuitive comparison.

---

## 🎯 Output Example

```
Shape Similarity: __,__%
```

The higher the similarity score, the more similar the handwriting samples are.

---

## 🛠️ Future Improvements

- **Automated Region Detection**: Automatically detect the handwritten region to eliminate the need for manual cropping.
- **Batch Processing**: Compare multiple pairs of images in one execution.
- **Deep Learning Integration**: Use a neural network to improve accuracy in detecting handwriting similarities.

---

## 📄 License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.

---

## 📝 Citation

If you would like to cite this project, please use the following reference:

De Bona, A. (2024). *Handwriting Similarity Detector for Ancient Greek Manuscripts*. GitHub repository. Available at: [https://github.com/ADeBona/Greek_Similarity](https://github.com/ADeBona/Greek_Similarity).
