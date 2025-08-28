# Not the most accurate, but works well if edge detection doesn't work
import time
import cv2
from skimage.metrics import structural_similarity as ssim


def list_cameras(max_index: int = 10):
    """Check which camera indices are available."""
    available = []
    for i in range(max_index + 1):
        cam = cv2.VideoCapture(i, cv2.CAP_DSHOW)
        if cam.isOpened():
            available.append(i)
            cam.release()
    return available


def wake_camera(index=0, warmup_frames=10):
    print(f"Opening camera index {index}...")
    cam = cv2.VideoCapture(index, cv2.CAP_DSHOW)
    if not cam.isOpened():
        raise RuntimeError(f"Could not open camera {index}")

    # Wake up by reading some frames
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


def compare_images(img1, img2):
    # Convert to grayscale for SSIM
    gray1 = cv2.cvtColor(img1, cv2.COLOR_BGR2GRAY)
    gray2 = cv2.cvtColor(img2, cv2.COLOR_BGR2GRAY)

    if gray1.shape != gray2.shape:
        gray2 = cv2.resize(gray2, (gray1.shape[1], gray1.shape[0]))

    score, _ = ssim(gray1, gray2, full=True)  # type: ignore
    return score


if __name__ == "__main__":
    start = time.time()
    print(f"Available cameras {list_cameras()}")

    print("Opening camera...")
    cam = wake_camera(1)

    print("Waiting 5s before capture...")
    time.sleep(5)

    frame = capture_frame(cam)
    cam.release()

    print("Loading reference image...")
    reference = cv2.imread("reference.png")
    if reference is None:
        raise FileNotFoundError("reference.png not found")

    # Force reference image to the captured frame's size
    if reference.shape[:2] != frame.shape[:2]:
        reference = cv2.resize(reference, (frame.shape[1], frame.shape[0]))

    score = compare_images(frame, reference)
    print(f"[RESULT] Similarity score: {score:.4f}")

    if score > 0.8:
        print("Images are very similar")
    else:
        print("Images differ")
    end = time.time()
    print(f"Elapsed time: {end - start:.2f} seconds")
