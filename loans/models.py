"""YOURS TO WRITE (milestone 1 in AGENTS.md).

You need three models:

Import   one uploaded file: file name, when it was uploaded, how many rows it had
Loan     one row of that file: the nine columns in loans/checks/rows.py, plus its row number
Issue    one problem found in a loan: field, code, message, and whether it is
         open, fixed or accepted

Questions to answer as you go (an interviewer may ask the same ones):
- Why DecimalField for money, and never FloatField?
- What should happen to the loans when an Import is deleted?
- A messy row may have no valid start date. Which fields must allow null?
- Which fields will you filter by often enough to want an index?
"""
