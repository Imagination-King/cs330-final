# Copy this file to config.py and fill in your MySQL details.
# (Any of these can also be set as environment variables with an MC_ prefix,
#  e.g. MC_DB_PASSWORD.)

DB_HOST = "localhost"
DB_PORT = 3306
DB_USER = "root"
DB_PASSWORD = ""
DB_NAME = "my_collection"

# Any long random string. Keeps form tokens and flash messages valid across restarts.
# Generate one with:  python -c "import secrets; print(secrets.token_hex(32))"
SECRET_KEY = "change-me"
