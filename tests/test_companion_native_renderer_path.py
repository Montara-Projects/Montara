"""Verify Windows renderer paths without requiring a Windows interpreter."""
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "companion"))
import video_jobs
import local_video


class RendererPathTests(unittest.TestCase):
    def test_external_mac_camera_uses_one_render_worker(self):
        self.assertEqual(local_video.segment_workers_for_sources(['/Volumes/Camera/A.MP4'],platform='darwin'),1)
        self.assertEqual(local_video.segment_workers_for_sources(['/tmp/A.MP4'],platform='darwin',cpu_count=4,memory_bytes=8*1024**3),2)
        self.assertEqual(local_video.segment_workers_for_sources(['/Volumes/Camera/A.MP4'],platform='linux',cpu_count=4,memory_bytes=8*1024**3),2)

    def test_windows_renderer_uses_scripts_python_exe(self):
        with tempfile.TemporaryDirectory() as tmp:
            worker = video_jobs.VideoJobs(Path(tmp))
            self.assertEqual(
                worker.renderer_python(platform="nt"),
                Path(tmp) / "video" / "venv" / "Scripts" / "python.exe",
            )

    def test_linux_and_mac_renderer_stay_unix(self):
        with tempfile.TemporaryDirectory() as tmp:
            worker = video_jobs.VideoJobs(Path(tmp))
            for platform in ("posix", "darwin"):
                self.assertEqual(
                    worker.renderer_python(platform=platform),
                    Path(tmp) / "video" / "venv" / "bin" / "python",
                )


if __name__ == "__main__":
    unittest.main()
