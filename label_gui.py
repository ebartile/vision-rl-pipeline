import sys
import os
import json
from PyQt5.QtWidgets import (QApplication, QMainWindow, QLabel, QVBoxLayout,
                             QWidget, QPushButton, QFileDialog, QGraphicsView,
                             QGraphicsScene, QGraphicsRectItem, QLineEdit,
                             QInputDialog, QHBoxLayout, QListWidget)
from PyQt5.QtGui import QPixmap, QImage, QPen, QBrush
from PyQt5.QtCore import Qt, QRectF

class AnnotationTool(QMainWindow):
    def __init__(self, frames_dir, annotations_file):
        super().__init__()
        self.frames_dir = frames_dir
        self.annotations_file = annotations_file
        self.frame_files = sorted([f for f in os.listdir(frames_dir) if f.endswith('.jpg')])
        self.current_frame_index = 0
        self.annotations = self.load_annotations()
        self.current_bboxes = []

        self.setWindowTitle("Annotation Tool")

        # Main layout
        main_layout = QHBoxLayout()

        # Image display
        self.scene = QGraphicsScene()
        self.view = QGraphicsView(self.scene)
        self.view.setMouseTracking(True)
        self.view.viewport().installEventFilter(self)

        # File list
        self.file_list_widget = QListWidget()
        self.file_list_widget.addItems(self.frame_files)
        self.file_list_widget.currentRowChanged.connect(self.select_frame)

        # Controls layout
        controls_layout = QVBoxLayout()
        self.next_button = QPushButton("Next")
        self.next_button.clicked.connect(self.next_frame)
        self.prev_button = QPushButton("Previous")
        self.prev_button.clicked.connect(self.prev_frame)
        self.save_button = QPushButton("Save Annotations")
        self.save_button.clicked.connect(self.save_annotations)

        controls_layout.addWidget(self.prev_button)
        controls_layout.addWidget(self.next_button)
        controls_layout.addWidget(self.save_button)
        controls_layout.addWidget(self.file_list_widget)

        main_layout.addLayout(controls_layout)
        main_layout.addWidget(self.view)

        # Set central widget
        central_widget = QWidget()
        central_widget.setLayout(main_layout)
        self.setCentralWidget(central_widget)

        self.load_frame()

    def load_annotations(self):
        if os.path.exists(self.annotations_file):
            with open(self.annotations_file, 'r') as f:
                return json.load(f)
        return {"images": [], "annotations": [], "categories": []}

    def save_annotations(self):
        with open(self.annotations_file, 'w') as f:
            json.dump(self.annotations, f, indent=4)
        print(f"Annotations saved to {self.annotations_file}")

    def load_frame(self):
        self.scene.clear()
        self.current_bboxes = []
        frame_path = os.path.join(self.frames_dir, self.frame_files[self.current_frame_index])
        pixmap = QPixmap(frame_path)
        self.scene.addPixmap(pixmap)
        self.view.setSceneRect(QRectF(pixmap.rect()))
        self.load_bboxes_for_current_frame()

    def select_frame(self, index):
        self.current_frame_index = index
        self.load_frame()

    def next_frame(self):
        if self.current_frame_index < len(self.frame_files) - 1:
            self.current_frame_index += 1
            self.file_list_widget.setCurrentRow(self.current_frame_index)
            self.load_frame()

    def prev_frame(self):
        if self.current_frame_index > 0:
            self.current_frame_index -= 1
            self.file_list_widget.setCurrentRow(self.current_frame_index)
            self.load_frame()

    def eventFilter(self, source, event):
        if source == self.view.viewport():
            if event.type() == 2: # MouseButtonPress
                self.start_pos = event.pos()
            elif event.type() == 3: # MouseButtonRelease
                self.end_pos = event.pos()
                self.add_bbox()
        return super().eventFilter(source, event)

    def add_bbox(self):
        rect = QRectF(self.start_pos, self.end_pos).normalized()

        label, ok = QInputDialog.getText(self, 'Input Dialog', 'Enter object label:')
        if ok and label:
            # Add to scene
            rect_item = self.scene.addRect(rect, QPen(Qt.red), QBrush(Qt.transparent))
            self.current_bboxes.append({"rect": rect, "label": label, "item": rect_item})

            # Add to annotations
            image_info = self.get_or_create_image_info()
            category_info = self.get_or_create_category_info(label)

            annotation_id = len(self.annotations['annotations']) + 1
            x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()

            new_annotation = {
                "id": annotation_id,
                "image_id": image_info['id'],
                "category_id": category_info['id'],
                "bbox": [x, y, w, h],
                "area": w * h,
                "iscrowd": 0
            }
            self.annotations['annotations'].append(new_annotation)

    def get_or_create_image_info(self):
        filename = self.frame_files[self.current_frame_index]
        for img in self.annotations['images']:
            if img['file_name'] == filename:
                return img

        image_id = len(self.annotations['images']) + 1
        pixmap = QPixmap(os.path.join(self.frames_dir, filename))
        new_image = {
            "id": image_id,
            "width": pixmap.width(),
            "height": pixmap.height(),
            "file_name": filename
        }
        self.annotations['images'].append(new_image)
        return new_image

    def get_or_create_category_info(self, label):
        for cat in self.annotations['categories']:
            if cat['name'] == label:
                return cat

        category_id = len(self.annotations['categories']) + 1
        new_category = {
            "id": category_id,
            "name": label,
            "supercategory": "none"
        }
        self.annotations['categories'].append(new_category)
        return new_category

    def load_bboxes_for_current_frame(self):
        image_info = self.get_or_create_image_info()
        image_id = image_info['id']

        for ann in self.annotations['annotations']:
            if ann['image_id'] == image_id:
                x, y, w, h = ann['bbox']
                rect = QRectF(x, y, w, h)
                self.scene.addRect(rect, QPen(Qt.green), QBrush(Qt.transparent))

def main():
    app = QApplication(sys.argv)

    frames_dir = 'data/frames'
    annotations_file = 'data/annotations/labels.json'

    if not os.path.exists(frames_dir):
        print(f"Error: The directory '{frames_dir}' does not exist.")
        print("Please run the training pipeline first to extract frames.")
        sys.exit(1)

    # Filter out .gitkeep
    files = [f for f in os.listdir(frames_dir) if f != '.gitkeep']

    if len(files) == 0:
        print(f"Error: The directory '{frames_dir}' contains no extracted frames.")
        print("Please run the training pipeline first to extract frames.")
        sys.exit(1)

    tool = AnnotationTool(frames_dir, annotations_file)
    tool.show()
    sys.exit(app.exec_())


if __name__ == '__main__':
    main()
