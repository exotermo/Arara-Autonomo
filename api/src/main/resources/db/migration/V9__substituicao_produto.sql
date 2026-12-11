ALTER TABLE product_candidate ADD COLUMN superseded_approval_id uuid UNIQUE REFERENCES approval_request(id);
CREATE UNIQUE INDEX one_current_candidate ON product_candidate(project_id) WHERE superseded_approval_id IS NULL;
ALTER TABLE product_candidate DROP CONSTRAINT product_candidate_project_id_key;
