import os
import math
import threading

import cv2
import numpy as np

from kivy.app import App
from kivy.clock import Clock
from kivy.graphics.texture import Texture
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.progressbar import ProgressBar
from kivy.uix.spinner import Spinner
from kivy.uix.slider import Slider
from kivy.uix.textinput import TextInput
from kivy.uix.scrollview import ScrollView

from plyer import filechooser


WIDTH = 540
HEIGHT = 960
FPS = 24


def ease(t):
    return 0.5 - 0.5 * math.cos(math.pi * t)


def resize_cover(img, w, h):
    ih, iw = img.shape[:2]

    scale = max(w / iw, h / ih)

    nw = int(iw * scale)
    nh = int(ih * scale)

    img = cv2.resize(
        img,
        (nw, nh),
        interpolation=cv2.INTER_AREA
    )

    x = max(0, (nw - w) // 2)
    y = max(0, (nh - h) // 2)

    return img[y:y+h, x:x+w]


def create_product_mask(image):

    h, w = image.shape[:2]

    mask = np.zeros(
        (h, w),
        dtype=np.uint8
    )

    margin_x = int(w * 0.10)
    margin_y = int(h * 0.08)

    rect = (
        margin_x,
        margin_y,
        w - margin_x * 2,
        h - margin_y * 2
    )

    bg_model = np.zeros(
        (1, 65),
        np.float64
    )

    fg_model = np.zeros(
        (1, 65),
        np.float64
    )

    try:

        cv2.grabCut(
            image,
            mask,
            rect,
            bg_model,
            fg_model,
            3,
            cv2.GC_INIT_WITH_RECT
        )

        result = np.where(
            (mask == cv2.GC_FGD) |
            (mask == cv2.GC_PR_FGD),
            255,
            0
        ).astype(np.uint8)

    except Exception:

        result = np.ones(
            (h, w),
            dtype=np.uint8
        ) * 255

    kernel = cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE,
        (5, 5)
    )

    result = cv2.morphologyEx(
        result,
        cv2.MORPH_CLOSE,
        kernel
    )

    result = cv2.GaussianBlur(
        result,
        (11, 11),
        0
    )

    return result


def camera_transform(
        image,
        progress,
        direction,
        zoom,
        rotation,
        movement):

    h, w = image.shape[:2]

    p = ease(progress)

    pan_x = 0
    pan_y = 0

    if direction == "Left → Right":

        pan_x = (
            -movement +
            2 * movement * p
        )

    elif direction == "Right → Left":

        pan_x = (
            movement -
            2 * movement * p
        )

    elif direction == "Up → Down":

        pan_y = (
            -movement +
            2 * movement * p
        )

    elif direction == "Down → Up":

        pan_y = (
            movement -
            2 * movement * p
        )

    elif direction == "Diagonal":

        pan_x = (
            -movement +
            2 * movement * p
        )

        pan_y = (
            movement -
            2 * movement * p
        )

    zoom_value = 1.0

    if zoom == "Zoom In":

        zoom_value = 1.0 + 0.08 * p

    elif zoom == "Zoom Out":

        zoom_value = 1.08 - 0.08 * p

    angle = (
        math.sin(p * math.pi * 2)
        * rotation
    )

    matrix = cv2.getRotationMatrix2D(
        (w / 2, h / 2),
        angle,
        zoom_value
    )

    matrix[0, 2] += pan_x
    matrix[1, 2] += pan_y

    return cv2.warpAffine(
        image,
        matrix,
        (w, h),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REFLECT
    )


def preserve_product(
        original,
        background,
        mask):

    alpha = (
        mask.astype(np.float32)
        / 255.0
    )

    alpha = np.expand_dims(
        alpha,
        axis=2
    )

    result = (
        original.astype(np.float32)
        * alpha
        +
        background.astype(np.float32)
        * (1 - alpha)
    )

    return np.clip(
        result,
        0,
        255
    ).astype(np.uint8)


class ProductMotionApp(App):

    def build(self):

        self.title = "Product Motion"

        self.image_path = None

        root = BoxLayout(
            orientation="vertical"
        )

        scroll = ScrollView()

        content = BoxLayout(
            orientation="vertical",
            padding=15,
            spacing=10,
            size_hint_y=None
        )

        content.bind(
            minimum_height=content.setter(
                "height"
            )
        )

        title = Label(
            text="[b]PRODUCT MOTION[/b]",
            markup=True,
            font_size=24,
            size_hint_y=None,
            height=55
        )

        content.add_widget(title)

        self.preview = Image(
            size_hint_y=None,
            height=300
        )

        content.add_widget(
            self.preview
        )

        select = Button(
            text="SELECT IMAGE",
            size_hint_y=None,
            height=55
        )

        select.bind(
            on_press=self.select_image
        )

        content.add_widget(select)

        content.add_widget(
            Label(
                text="Duration",
                size_hint_y=None,
                height=30
            )
        )

        self.duration = Spinner(
            text="5 seconds",
            values=(
                "3 seconds",
                "5 seconds",
                "10 seconds"
            ),
            size_hint_y=None,
            height=50
        )

        content.add_widget(
            self.duration
        )

        content.add_widget(
            Label(
                text="Camera Movement",
                size_hint_y=None,
                height=30
            )
        )

        self.direction = Spinner(
            text="Left → Right",
            values=(
                "Left → Right",
                "Right → Left",
                "Up → Down",
                "Down → Up",
                "Diagonal"
            ),
            size_hint_y=None,
            height=50
        )

        content.add_widget(
            self.direction
        )

        content.add_widget(
            Label(
                text="Zoom",
                size_hint_y=None,
                height=30
            )
        )

        self.zoom = Spinner(
            text="Zoom In",
            values=(
                "No Zoom",
                "Zoom In",
                "Zoom Out"
            ),
            size_hint_y=None,
            height=50
        )

        content.add_widget(
            self.zoom
        )

        content.add_widget(
            Label(
                text="Movement Amount",
                size_hint_y=None,
                height=30
            )
        )

        self.movement = Slider(
            min=1,
            max=30,
            value=8,
            size_hint_y=None,
            height=45
        )

        content.add_widget(
            self.movement
        )

        content.add_widget(
            Label(
                text="Rotation",
                size_hint_y=None,
                height=30
            )
        )

        self.rotation = Slider(
            min=0,
            max=5,
            value=1,
            size_hint_y=None,
            height=45
        )

        content.add_widget(
            self.rotation
        )

        self.progress = ProgressBar(
            max=100,
            value=0,
            size_hint_y=None,
            height=25
        )

        content.add_widget(
            self.progress
        )

        self.status = Label(
            text="Ready",
            size_hint_y=None,
            height=40
        )

        content.add_widget(
            self.status
        )

        generate = Button(
            text="GENERATE VIDEO",
            size_hint_y=None,
            height=65
        )

        generate.bind(
            on_press=self.generate
        )

        content.add_widget(generate)

        scroll.add_widget(content)

        root.add_widget(scroll)

        return root

    def select_image(self, instance):

        filechooser.open_file(
            filters=[
                "*.jpg",
                "*.jpeg",
                "*.png",
                "*.webp"
            ],
            on_selection=self.file_selected
        )

    def file_selected(self, selection):

        if not selection:
            return

        self.image_path = selection[0]

        img = cv2.imread(
            self.image_path
        )

        if img is None:
            self.status.text = "Cannot read image"
            return

        img = resize_cover(
            img,
            540,
            540
        )

        img = cv2.cvtColor(
            img,
            cv2.COLOR_BGR2RGB
        )

        texture = Texture.create(
            size=(
                img.shape[1],
                img.shape[0]
            ),
            colorfmt="rgb"
        )

        texture.blit_buffer(
            img.tobytes(),
            colorfmt="rgb",
            bufferfmt="ubyte"
        )

        texture.flip_vertical()

        self.preview.texture = texture

        self.status.text = "Image selected ✓"

    def generate(self, instance):

        if not self.image_path:

            self.status.text = (
                "Please select image first"
            )

            return

        self.status.text = "Generating..."

        self.progress.value = 0

        thread = threading.Thread(
            target=self.generate_video
        )

        thread.daemon = True
        thread.start()

    def generate_video(self):

        try:

            image = cv2.imread(
                self.image_path
            )

            image = resize_cover(
                image,
                WIDTH,
                HEIGHT
            )

            duration = int(
                self.duration.text.split()[0]
            )

            total_frames = (
                duration * FPS
            )

            self.update(
                "Detecting product...",
                5
            )

            mask = create_product_mask(
                image
            )

            output_dir = self.user_data_dir

            os.makedirs(
                output_dir,
                exist_ok=True
            )

            output = os.path.join(
                output_dir,
                "ProductMotion.mp4"
            )

            fourcc = cv2.VideoWriter_fourcc(
                *"mp4v"
            )

            writer = cv2.VideoWriter(
                output,
                fourcc,
                FPS,
                (WIDTH, HEIGHT)
            )

            if not writer.isOpened():

                raise Exception(
                    "Video encoder unavailable"
                )

            for i in range(
                total_frames
            ):

                p = i / max(
                    total_frames - 1,
                    1
                )

                bg = camera_transform(
                    image,
                    p,
                    self.direction.text,
                    self.zoom.text,
                    self.rotation.value,
                    self.movement.value
                )

                frame = preserve_product(
                    image,
                    bg,
                    mask
                )

                writer.write(frame)

                percent = int(
                    10 +
                    85 *
                    (i + 1) /
                    total_frames
                )

                self.update(
                    "Generating "
                    + str(i + 1)
                    + "/"
                    + str(total_frames),
                    percent
                )

            writer.release()

            self.update(
                "VIDEO SAVED",
                100
            )

        except Exception as e:

            self.update(
                "Error: " + str(e),
                0
            )

    def update(self, text, value):

        Clock.schedule_once(
            lambda dt: self.set_status(
                text,
                value
            )
        )

    def set_status(self, text, value):

        self.status.text = text
        self.progress.value = value


if __name__ == "__main__":
    ProductMotionApp().run()
