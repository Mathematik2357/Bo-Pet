"""Synthetic pose changes against a reused Qt backing image."""
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch, Mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))


def run():
    from desktop_pet.app import DesktopPet, QApplication, State
    from desktop_pet.core.config import load_config
    from PyQt6.QtGui import QImage, QPainter
    from PyQt6.QtCore import Qt
    from desktop_pet.platforms.macos.macos_ui import suppress_shadow
    app = QApplication([])
    with patch.object(sys, "platform", "darwin"):
        pet = DesktopPet(load_config())
        assert pet.windowFlags() & Qt.WindowType.NoDropShadowWindowHint
    pet.show()
    assert sum(isinstance(w,DesktopPet) for w in app.topLevelWidgets()) == 1
    setter, invalidate = Mock(), Mock()
    suppress_shadow(iter([True,False]).__next__, setter, invalidate)
    suppress_shadow(lambda: False, setter, invalidate)
    setter.assert_called_once_with(False)
    invalidate.assert_called_once()
    count = changed = 0
    for size,dpr in ((150,1),(300,2),(200,1.5)):
        pet.setFixedSize(size,size)
        def image():
            img = QImage(round(size*dpr),round(size*dpr),QImage.Format.Format_ARGB32_Premultiplied)
            img.setDevicePixelRatio(dpr)
            img.fill(0)
            return img
        reused = image()
        for role,skin in (("hatsune","default"),("hatsune","pajamas"),("hutao","default"),("hatsune","default")):
            if pet.current_character!=role:
                assert pet.switch_character(role)
            if pet.current_skin!=skin:
                assert pet.switch_skin(skin)
            pet.setFixedSize(size,size)
            pet.hide()
            pet.show()
            for i,pose in enumerate([None,"walk","walk_2","walk","walk_2",None,"hover","drag","sleep","sweat","missing",None]):
                pet.setWindowOpacity(0.6 if i%2 else 1)
                pet.state = State.WALKING if pose in ("walk","walk_2") else State.IDLE
                pet._pose = "walk" if pet.state==State.WALKING else pose
                pet._walk_direction = -1 if i in (3,4) else 1
                pet._walk_frame_index = int(pose=="walk_2")
                pet._walk_offset = -2.5 if i%2 else 0
                before = bytes(reused.constBits().asstring(reused.sizeInBytes()))[3::4]
                fresh = image()
                for img in (reused,fresh):
                    painter=QPainter(img)
                    pet.paint_frame(painter)
                    painter.end()
                assert reused==fresh
                alpha=fresh.constBits().asstring(fresh.sizeInBytes())[3::4]
                changed += sum(bool(a and not b) for a,b in zip(before,alpha))
                count += 1
        pet.state=State.IDLE
        pet._walk_frame_index=0
    assert changed>0
    pet._sound_effects.shutdown()
    print("PASS frames",count,"old pixels cleared",changed)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["DESKTOPPET_DATA_DIR"]=tmp
        run()
