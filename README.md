# Insurance Sales & Payout Dashboard (Django) - v2

## Run (use a NEW folder / delete the old db.sqlite3 first)
```
python -m venv venv
venv\Scripts\activate          # Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
python manage.py makemigrations dashboard
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```
- Dashboard : http://127.0.0.1:8000
- Admin     : http://127.0.0.1:8000/admin  -> Policys -> Add

## How admin and dashboard work together
- Add / edit / delete a record in Admin -> the dashboard picks it up automatically within ~10 seconds
  (or press the Refresh button, or reload the page).
- Fields calculated automatically on Save: Total Payout, After TDS, Margin, G Margin %, CB Amount, Incentive
  (also Month, Year-Month, and Net Premium if left 0).

## Formulas  (dashboard/calculations.py  -  EDIT IF YOURS DIFFER)
| Field | Formula |
|---|---|
| Net Premium (if 0) | TP + OD |
| Total Payout | OD x PO_on_OD% + TP x PO_on_TP%  (if either given), else Net x PO_on_Net% |
| After TDS | Total Payout - Total Payout x TDS_PERCENT% |
| Margin | After TDS |
| G Margin % | Margin / Net Premium x 100 |
| CB Amount | Gross Premium - Pay Agreed Amount (0 if agreed amount blank) |
| Incentive | After TDS x INCENTIVE_PERCENT% |

TDS_PERCENT (5) and INCENTIVE_PERCENT (10) are in config/settings.py.
Excel/CSV uploads keep the values from your file; formulas run only when a record is saved in Admin.
