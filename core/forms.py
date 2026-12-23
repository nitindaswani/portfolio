from django import forms
from PIL import Image


class ProjectArtworkField(forms.ImageField):
    allowed_formats = ("JPEG", "PNG", "WEBP")

    def to_python(self, data):
        if data:
            if data.size > 5 * 1024 * 1024:
                raise forms.ValidationError("Upload an image of 5 MB or less.")
            try:
                with Image.open(data, formats=self.allowed_formats) as image:
                    if image.width * image.height > 20_000_000 or getattr(image, "n_frames", 1) != 1:
                        raise forms.ValidationError("Use a single-frame image of no more than 20 megapixels.")
            except (Image.DecompressionBombError, OSError, ValueError) as error:
                raise forms.ValidationError("Upload a JPEG, PNG, or WebP image.") from error
            finally:
                data.seek(0)
        return super().to_python(data)


class ContactForm(forms.Form):
    name = forms.CharField(max_length=100, widget=forms.TextInput(attrs={"autocomplete": "name"}))
    email = forms.EmailField(max_length=254, widget=forms.EmailInput(attrs={"autocomplete": "email"}))
    message = forms.CharField(max_length=2500, widget=forms.Textarea(attrs={"rows": 4}))


class AskForm(forms.Form):
    question = forms.CharField(
        max_length=600,
        widget=forms.TextInput(attrs={"placeholder": "Ask about a project or skill…", "autocomplete": "off"}),
    )
