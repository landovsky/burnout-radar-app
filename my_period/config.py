import os

FITBIT_CLIENT_ID = os.environ["FITBIT_OAUTH_CLIENT_ID"]
FITBIT_CLIENT_SECRET = os.environ["FITBIT_OAUTH_CLIENT_SECRET"]
FITBIT_REDIRECT_URL = os.environ["FITBIT_OAUTH_REDIRECT_URL"]

FITBIT_AUTH_URL = "https://www.fitbit.com/oauth2/authorize"
FITBIT_TOKEN_URL = "https://api.fitbit.com/oauth2/token"

FITBIT_SCOPES = "sleep heartrate activity respiratory_rate temperature oxygen_saturation"
