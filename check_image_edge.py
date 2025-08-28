# More accurate but if there is no edge (e.g. dark room), it may fail
import time
import cv2
import numpy as np


# For debugging
def list_cameras(max_index: int = 4):
    """Check which camera indices are available"""
    available = []
    for i in range(max_index + 1):
        cam = cv2.VideoCapture(i, cv2.CAP_DSHOW)
        if cam.isOpened():
            available.append(i)
            cam.release()
    return available


def wake_camera(index=0, warmup_frames=10):
    """Open camera and read some frames to wake it up"""
    print(f"Opening camera index {index}...")
    cam = cv2.VideoCapture(index, cv2.CAP_DSHOW)
    if not cam.isOpened():
        raise RuntimeError(f"Could not open camera {index}")
    for _ in range(warmup_frames):
        cam.read()
    return cam


def capture_frame(cam):
    ok, frame = cam.read()
    if not ok or frame is None:
        raise RuntimeError("Failed to capture frame")
    # For debugging - uncommenting next line will save image to disk
    # cv2.imwrite("debug_capture.jpg", frame)
    return frame


def edge_similarity(img1, img2):
    gray1 = cv2.cvtColor(img1, cv2.COLOR_BGR2GRAY)
    gray2 = cv2.cvtColor(img2, cv2.COLOR_BGR2GRAY)

    # Resize reference to match capture
    if gray1.shape != gray2.shape:
        gray2 = cv2.resize(gray2, (gray1.shape[1], gray1.shape[0]))

    # Canny edge detection
    edges1 = cv2.Canny(gray1, 100, 200)
    edges2 = cv2.Canny(gray2, 100, 200)

    # Compare edges by counting matching pixels
    match = np.sum(edges1 == edges2)
    total = edges1.size
    return match / total


if __name__ == "__main__":
    start = time.time()
    print("Scanning for cameras...")
    available = list_cameras(4)
    if not available:
        raise RuntimeError("No cameras found")
    print(f"Available cameras: {available}")

    cam = wake_camera(1)

    print("Waiting 5s before capture...")
    time.sleep(5)

    frame = capture_frame(cam)
    cam.release()

    print("Loading reference...")
    reference = cv2.imread("reference.png")
    if reference is None:
        raise FileNotFoundError("reference.png not found")

    score = edge_similarity(frame, reference)
    print(f"Edge similarity: {score:.4f}")

    if score > 0.8:
        print("Images look similar")
    else:
        print("Images differ")
    end = time.time()

    print(f"Elapsed time: {end - start:.2f} seconds")
