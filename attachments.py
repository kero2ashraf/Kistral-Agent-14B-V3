"""Local image validation and bounded attachment handling."""
from dataclasses import dataclass
from collections import OrderedDict
import base64
import hashlib
import io
from pathlib import Path

IMAGE_EXTENSIONS=("png","jpg","jpeg","webp")
MAX_IMAGES=3
MAX_DOCUMENTS=4
MAX_IMAGE_BYTES=10*1024*1024
MAX_PIXELS=24_000_000
MAX_EDGE=1280

@dataclass(frozen=True)
class ImageAttachment:
    name:str
    encoded:str
    width:int
    height:int

def prepare_image(name,data):
    from PIL import Image, ImageOps, UnidentifiedImageError
    if not data or len(data)>MAX_IMAGE_BYTES:
        raise ValueError("Images must be non-empty and at most 10 MB.")
    try:
        with Image.open(io.BytesIO(data)) as img:
            if img.format not in ("PNG","JPEG","WEBP"):raise ValueError("Use PNG, JPEG or WebP.")
            if img.width*img.height>MAX_PIXELS:raise ValueError("Image exceeds 24 megapixels.")
            img=ImageOps.exif_transpose(img)
            img.thumbnail((MAX_EDGE,MAX_EDGE))
            if "A" in img.getbands() or "transparency" in img.info:
                rgba=img.convert("RGBA")
                rgb=Image.new("RGB",rgba.size,"white")
                rgb.paste(rgba,mask=rgba.getchannel("A"))
            else:rgb=img.convert("RGB")
            out=io.BytesIO()
            rgb.save(out,format="PNG",optimize=False)
            return ImageAttachment(Path(name).name,base64.b64encode(out.getvalue()).decode("ascii"),*rgb.size)
    except (UnidentifiedImageError,OSError,Image.DecompressionBombError) as exc:
        raise ValueError("Invalid or unsupported image.") from exc

class ImageCache:
    def __init__(self):self.items=OrderedDict()
    def get(self,name,data):
        key=(name,hashlib.sha256(data).hexdigest());hit=key in self.items
        if not hit:self.items[key]=prepare_image(name,data)
        self.items.move_to_end(key)
        while len(self.items)>MAX_IMAGES:self.items.popitem(last=False)
        return self.items[key],hit
    def clear(self):self.items.clear()
