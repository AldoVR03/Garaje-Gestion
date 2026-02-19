from django.core.files.storage import Storage

class MockFileSystemStorage(Storage):
    """
    A mock storage system for Vercel (read-only filesystem).
    It simulates saving files by returning the name but does not write to disk.
    This prevents 500 errors when uploads are attempted.
    """
    def _open(self, name, mode='rb'):
        return None

    def _save(self, name, content):
        # Simulate clean filename return without saving
        return name

    def exists(self, name):
        return False

    def url(self, name):
        return f"/media/{name}"
