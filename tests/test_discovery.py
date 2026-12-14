"""Check upload boundaries without installing image models or contacting a provider."""

import sys
from unittest.mock import AsyncMock, Mock, patch

import pytest

from scripts import discover


@pytest.fixture
def geo_tools(monkeypatch):
    monkeypatch.syspath_prepend(str(discover.GEO_ROOT / "scripts"))
    image = Mock()
    image.write_working_copy.return_value = None
    with patch.dict(sys.modules, {"_image": image}):
        import intake
        import revimg

        monkeypatch.setattr(revimg, "run", AsyncMock(return_value=[]))
        yield intake, revimg


@pytest.mark.parametrize("provider", [None, "baidu", "yandex"])
def test_local_intake_and_explicit_upload_scope(geo_tools, tmp_path, monkeypatch, provider):
    intake, revimg = geo_tools
    photo = tmp_path / "original photo.jpg"
    photo.touch()
    out = tmp_path / "intake"
    uploads = []

    def run_step(cmd, **kwargs):
        if cmd[2].endswith("revimg.py"):
            uploads.append(cmd[2:])
        if cmd[2].endswith("imgprep.py") and cmd[3] == "variants":
            (out / "variants" / "crop.jpg").touch()
        if cmd[2].endswith("ocr.py"):
            return 1, "", "OCR unavailable"
        return 0, "{}", ""

    monkeypatch.setattr(intake, "_run", run_step)
    argv = ["intake.py", str(photo), "--out-dir", str(out)]
    if provider:
        argv.extend(["--allow-upload-to", provider])
    monkeypatch.setattr(sys, "argv", argv)
    intake.main()
    assert "ocr.png" not in (out / "intake.md").read_text(encoding="utf-8")
    if provider is None:
        assert uploads == []
        monkeypatch.setattr(sys, "argv", ["revimg.py", str(photo), "--out-dir", str(out)])
        with pytest.raises(SystemExit) as exc:
            revimg.main()
        assert exc.value.code == 2
        revimg.run.assert_not_called()
    else:
        assert len(uploads) == 1
        monkeypatch.setattr(sys, "argv", uploads[0])
        revimg.main()
        assert revimg.run.await_args.args[:2] == ([photo], [provider])
