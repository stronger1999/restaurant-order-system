# Numidia · Restaurant Order System

I started this project for my Information Systems Engineering course. I wanted to see what happens between someone clicking “Place order” and the kitchen actually getting the order. I picked an Algerian restaurant as the example, with prices in Polish złoty.

The part I found most interesting was keeping track of two things at once. A customer can submit an order and still owe money at the counter. That's why a payment has its own status. You can try it by opening the app in two browser windows.

![Numidia homepage](docs/home.png)

## Running it on Windows

I used Python 3.12. You can run the demo with SQLite, so you don't need a database server or a payment account.

1. Extract the whole ZIP into a writable folder.
2. Double-click **start-windows.cmd**. The first run downloads the Python packages, creates the database and adds 12 dishes.
3. Choose **Y** to create your own admin account. The password stays invisible while you type. If you already have one, choose **N**.
4. Open [the restaurant](http://127.0.0.1:8000/) once the server starts. Leave the terminal open. Press Ctrl+C to stop it.

If Windows can't find `py`, install Python 3.12 with the Python launcher, then reopen CMD.

### If you prefer using CMD

Run these commands from the folder containing manage.py.

```bat
py -3.12 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py createsuperuser
python manage.py runserver
```

On Linux or macOS, use `python3.12 -m venv .venv` and `source .venv/bin/activate` for the first two commands. After setup I just activate the environment and run `python manage.py runserver`.

## A two-minute demo

1. In one window sign in with the admin account and open [Kitchen](http://127.0.0.1:8000/kitchen/).
2. In a private window open [the menu](http://127.0.0.1:8000/menu/), search for couscous and order two portions. With the sample menu the total should be 92 PLN.
3. Go to checkout, create a customer account, choose a table and select **Pay at the counter**.
4. Back in the kitchen, confirm the payment and move the order through **Start preparing**, **Mark ready** and **Mark served**. The customer can follow it under **My orders**. Both pages check for changes every 10 seconds when visible. You can also refresh manually.
5. For a second order try **BLIK simulator** and select a decline. The rejected order stays in the history and the dishes stay in the cart so you can try again.

The restaurant and all payments in the web interface are fictional. The simulator never asks for a real banking code. The sales totals are demo data.

![Kitchen board](docs/kitchen.png)

More screenshots are in the [menu](docs/menu.png), [dish details](docs/dish.png), [phone checkout](docs/checkout-mobile.png) and [order history](docs/orders-mobile.png).

## What I used

- Django templates, CSS and a little JavaScript for the customer pages and kitchen board.
- Django REST Framework and Simple JWT for the API. The website itself uses Django sessions.
- SQLite for the quick setup. I also kept a Docker Compose configuration for MySQL and RabbitMQ.
- Celery for logging order and payment updates. Locally these tasks run in the same process. They don't send email or SMS.

To edit prices, upload your own food photos or add tables, use [Django admin](http://127.0.0.1:8000/secure-admin-2026/). The example food pictures are AI-generated illustrations. An uploaded photo takes priority. Running `seed_demo` again adds missing dishes by name and leaves existing prices and accounts alone.

## A couple of things I changed

The first checkout page put the summary beside the form even on a phone. At 390 pixels wide the text was breaking into tiny pieces, so now the summary moves below the form.

I also had a bug where the app emptied the cart after a declined payment. It was frustrating to add every dish again. There's now a test for that case, and each checkout has a unique ID to avoid saving the same order twice.

## Tests

With the virtual environment active, run these from the project folder.

```sh
python manage.py check
python manage.py makemigrations --check --dry-run
python -m coverage run --source=accounts,orders,payments,restaurant,frontend manage.py test --settings=restaurant_system.test_settings
python -m coverage report -m
```

The test database is temporary. For the separate browser test, optional integrations and API examples, see [development notes](docs/development.md).

## What I'd still like to add

I'd like to try the kitchen board with a few people ordering at the same time and compare the current polling with live updates. I'd also like to add a Polish version of the menu.

This is a local university project. Keep the development server private. It isn't ready to take real payments or handle public traffic.
