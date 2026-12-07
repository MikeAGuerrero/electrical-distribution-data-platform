INSERT INTO gold.dim_branch(branch_id,branch_name)
SELECT (r->>'branch_id')::smallint,r->>'branch_name' FROM control.checkpoints c
CROSS JOIN LATERAL jsonb_array_elements(c.metadata->'rows') r WHERE c.checkpoint_key='file:branches'
ON CONFLICT(branch_id) DO UPDATE SET branch_name=EXCLUDED.branch_name WHERE gold.dim_branch.branch_name IS DISTINCT FROM EXCLUDED.branch_name;
