-- The summary of one uploaded file, written by hand before the Django version.
-- :import_id is the id of the file (loans_import.id).
-- Runs on SQLite and Postgres. A test runs every query here and checks it agrees with the
-- summary page, so each query starts with a "-- name:" line the test can find.
--
-- Values that could not be read are NULL. SUM and COUNT(column) skip NULLs, so an
-- unreadable amount counts as nothing rather than as 0 or as an error.

-- name: totals
-- Total lent, total still owed, and how many loans the file has.
SELECT
    COALESCE(SUM(principal), 0) AS total_lent,
    COALESCE(SUM(balance), 0)   AS total_owed,
    COUNT(*)                    AS loan_count
FROM loans_loan
WHERE upload_id = :import_id;

-- name: late
-- How many loans are late, and how much is still owed on them.
SELECT
    COUNT(*)                  AS late_count,
    COALESCE(SUM(balance), 0) AS late_owed
FROM loans_loan
WHERE upload_id = :import_id
  AND status = 'late';

-- name: top_borrowers
-- The five borrowers who owe the most. A borrower can have several loans, so add them up.
-- Blank names are left out: they are not one borrower. Ties go in name order.
SELECT
    borrower,
    SUM(balance) AS owed
FROM loans_loan
WHERE upload_id = :import_id
  AND borrower <> ''
GROUP BY borrower
HAVING SUM(balance) IS NOT NULL
ORDER BY owed DESC, borrower
LIMIT 5;
