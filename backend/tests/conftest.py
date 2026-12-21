import os

os.environ.setdefault("POSTGRES_DB", "test")
os.environ.setdefault("POSTGRES_USER", "test")
os.environ.setdefault("POSTGRES_PASSWORD", "test-database-password")
os.environ.setdefault("JWT_SECRET", "test-jwt-secret-that-is-long-enough-123456")
os.environ.setdefault("BOOTSTRAP_ADMIN_EMAIL", "bootstrap@example.com")
os.environ.setdefault("BOOTSTRAP_ADMIN_PASSWORD", "test-bootstrap-password-long")
