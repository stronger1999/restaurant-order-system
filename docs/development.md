# Development notes

## Local settings

The default configuration uses SQLite and eager Celery tasks. The first local run generates a secret in .local-key. Keep that file, .env, media and the database out of Git. For optional settings copy .env.example to .env. Environment variables take precedence. Boolean values use True and False.

If upgrading an older copy, back up your database and media first. Run migrations before restarting. Rotate the old demo administrator password with `python manage.py changepassword admin` if you previously used the old seed command. This version does not create, change or remove admin accounts during seeding.

## Browser test

Use a fresh disposable database with the 12 demo dishes. The script creates customer accounts and test orders. Start the server and create a staff account as in the main README. In a second terminal with the environment active, install Playwright using `python -m pip install playwright` and `python -m playwright install chromium`. Set STAFF_USER and STAFF_PASSWORD in that terminal to the temporary staff credentials, then run `python tests/browser.py`. URL defaults to http://127.0.0.1:8000. Set SNAPS=1 only if you want to replace the screenshots.

The script checks desktop and phone layouts, the cart total, registration, counter approval, order stages, payment decline and retry, sign-out and sign-in. Test accounts are only for a throwaway database.

## API

Open [Swagger](http://127.0.0.1:8000/api/docs/) or fetch /api/schema/. To validate the generated schema run `python manage.py spectacular --validate --fail-on-warn --file schema.yaml`.

| Request | Purpose |
| --- | --- |
| POST /api/auth/register/ | Supply username, email and password |
| POST /api/auth/token/ | Exchange username and password for access and refresh tokens |
| POST /api/auth/token/refresh/ | Send the refresh token |
| GET /api/auth/me/ | Read your account |
| GET /api/menu-items/ | List dishes |
| POST /api/orders/ | Create a draft with optional table ID and notes |
| POST /api/orders/{id}/add_item/ | Send menu_item_id and quantity |
| POST /api/orders/{id}/submit/ | Submit a nonempty draft |
| POST /api/payments/offline/ | Send order_id for staff review |
| POST /api/payments/online/ | Send order_id and sandbox_token |
| POST /api/payments/{id}/approve_offline/ | Staff confirm a pending payment |
| POST /api/payments/{id}/reject_offline/ | Staff reject a pending payment |
| POST /api/orders/{id}/mark_preparing/ | Staff start a paid order |
| POST /api/orders/{id}/mark_ready/ | Staff mark the order ready |
| POST /api/orders/{id}/complete/ | Staff mark the order served |

For protected API calls include the header `Authorization: Bearer <access_token>`. The old demo social-login endpoint has been removed. Google sign-in is optional through Django's browser redirect only. Configure GOOGLE_OAUTH_CLIENT_ID and GOOGLE_OAUTH_CLIENT_SECRET and register the exact redirect URI for the host, for example http://127.0.0.1:8000/complete/google-oauth2/.

In default API demo mode, use tok_success or tok_fail. The optional Stripe API branch accepts only a test secret and pm_card_visa or pm_card_chargeDeclined with STRIPE_DEMO_MODE=False. Tests mock the Stripe response. The web BLIK simulator stays local regardless of the Stripe setting.

## Docker Compose

This is an optional local development configuration. Docker Compose uses a separate database volume. Keep its sample credentials private to the local stack and use a new volume for this version. Back up any old volume before changing database versions.

Run `docker compose up --build` and wait for the migrations. In another terminal run `docker compose exec web python manage.py createsuperuser`. Visit the same address as the native setup. Use `docker compose down` to stop without dropping the data. The worker logs notifications. Google and Stripe overrides for the native setup are not forwarded automatically to containers.

## Verification scope

Local acceptance testing used Python 3.12, SQLite, eager tasks and Chromium. The Windows launcher, hosted Actions runner, Docker stack, real Google sign-in and Stripe network requests require their respective environments. A passing local test run does not verify those services.
