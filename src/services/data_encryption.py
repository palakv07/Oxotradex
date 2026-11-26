from cryptography.fernet import Fernet

class APIKeyEncryptorSimple:
    """Simple Fernet‑based encryptor for API keys.

    Parameters
    ----------
    master_key: str
        Base64‑url‑encoded 32‑byte key generated via ``Fernet.generate_key()``.
    """
    def __init__(self, master_key: str):
        self.cipher = Fernet(master_key)

    def encrypt(self, plaintext: str) -> str:
        """Encrypt ``plaintext`` and return a UTF‑8 string token."""
        return self.cipher.encrypt(plaintext.encode()).decode()

    def decrypt(self, token: str) -> str:
        """Decrypt a token produced by :meth:`encrypt`."""
        return self.cipher.decrypt(token.encode()).decode()
