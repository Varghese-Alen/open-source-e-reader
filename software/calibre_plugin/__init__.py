"""Send to E-Reader: a Calibre plugin that puts books on the e-reader over Wi-Fi."""
from calibre.customize import InterfaceActionBase


class SendToEReader(InterfaceActionBase):
    name = "Send to E-Reader"
    description = "Sends the selected books to the e-reader over Wi-Fi. Other formats are converted to EPUB first."
    supported_platforms = ["windows", "osx", "linux"]
    author = "Alen Mammen Varghese"
    version = (0, 1, 0)
    minimum_calibre_version = (6, 0, 0)
    actual_plugin = "calibre_plugins.ereader.action:SendAction"
