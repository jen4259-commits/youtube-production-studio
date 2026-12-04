import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

from youtube_upload import UPLOAD_CHUNK_SIZE, upload_to_youtube


class YouTubeUploadTests(unittest.TestCase):
    def test_upload_uses_resumable_chunks_and_reports_progress(self):
        class UploadStatus:
            def __init__(self, value):
                self.value = value

            def progress(self):
                return self.value

        response = {"id": "uploaded-video-id"}
        request = Mock()
        request.next_chunk.side_effect = [
            (UploadStatus(0.5), None),
            (UploadStatus(1.0), response),
        ]
        youtube = Mock()
        youtube.videos.return_value.insert.return_value = request
        progress = []

        with tempfile.TemporaryDirectory() as temp_dir:
            video_path = Path(temp_dir) / "final.mp4"
            video_path.write_bytes(b"mp4")
            with patch("youtube_upload.get_authenticated_service", return_value=youtube), \
                    patch("youtube_upload.MediaFileUpload") as media_upload:
                result = upload_to_youtube(
                    str(video_path),
                    "Episode title",
                    "Episode description",
                    progress_callback=progress.append,
                )

        self.assertEqual(result, response)
        self.assertEqual(progress, [0.5, 1.0])
        media_upload.assert_called_once_with(
            str(video_path),
            chunksize=UPLOAD_CHUNK_SIZE,
            resumable=True,
            mimetype="video/mp4",
        )
        self.assertEqual(
            request.next_chunk.call_args_list,
            [call(num_retries=3), call(num_retries=3)],
        )

    def test_upload_rejects_missing_video_before_authentication(self):
        with patch("youtube_upload.get_authenticated_service") as authenticate:
            with self.assertRaises(FileNotFoundError):
                upload_to_youtube("/missing/video.mp4", "Episode", "")
        authenticate.assert_not_called()

    def test_upload_rejects_invalid_title_and_privacy_before_authentication(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            video_path = Path(temp_dir) / "final.mp4"
            video_path.write_bytes(b"mp4")
            with patch("youtube_upload.get_authenticated_service") as authenticate:
                with self.assertRaises(ValueError):
                    upload_to_youtube(str(video_path), "", "")
                with self.assertRaises(ValueError):
                    upload_to_youtube(
                        str(video_path),
                        "Episode",
                        "",
                        privacy_status="invalid",
                    )
            authenticate.assert_not_called()


if __name__ == "__main__":
    unittest.main()
