-- Number of listings in the tag as shown on the listing page ("25,765 results"): the competition proxy.
ALTER TABLE snapshots ADD COLUMN total_results INTEGER;
