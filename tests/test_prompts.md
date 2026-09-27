# RiboDiffusion MCP Integration Test Prompts

## Tool Discovery Tests

### Prompt 1: List All Tools
```
What MCP tools are available from RiboDiffusion? Give me a brief description of each tool.
```

### Prompt 2: Tool Categories
```
Categorize the RiboDiffusion tools into sync tools (fast operations) and submit tools (long-running operations). Explain the difference.
```

### Prompt 3: Tool Details
```
Explain how to use the analyze_rna_structure tool, including all parameters and what kind of output I can expect.
```

## Sync Tool Tests

### Prompt 4: Structure Analysis
```
Use analyze_rna_structure with input_file='examples/data/sample_rna.pdb' and show me the results.
```

### Prompt 5: Sequence Generation
```
Generate 5 RNA sequences of length 30 using generate_rna_sequences and save the output to results/generated_sequences.json.
```

### Prompt 6: Minimal Inverse Folding
```
Run inverse_fold_rna_minimal on examples/data/sample_rna.pdb with n_samples=3 and temperature=1.2.
```

### Prompt 7: PDB Validation
```
Validate the PDB file examples/data/sample_rna.pdb using validate_pdb_file.
```

### Prompt 8: Error Handling - Invalid File
```
Try running analyze_rna_structure with a non-existent file '/fake/path/nonexistent.pdb'.
```

### Prompt 9: Error Handling - Invalid Parameters
```
Try generating RNA sequences with invalid parameters: num_sequences=-5 and sequence_length=0.
```

## Submit API Tests

### Prompt 10: Submit Long Task
```
Submit a full RiboDiffusion inverse folding job for examples/data/sample_rna.pdb using submit_rna_inverse_folding with n_samples=2 and sampling_steps=20.
```

### Prompt 11: Check Job Status
```
What's the status of job [job_id_from_previous]? Use get_job_status.
```

### Prompt 12: List All Jobs
```
List all submitted jobs using list_jobs. Show me their current status.
```

### Prompt 13: Get Job Results
```
Show me the results of job [job_id] using get_job_result.
```

### Prompt 14: View Job Logs
```
Show the last 20 lines of logs for job [job_id] using get_job_log.
```

### Prompt 15: Cancel Job
```
Cancel the running job [job_id] using cancel_job.
```

### Prompt 16: Submit Sequence Generation
```
Submit large-scale sequence generation using submit_sequence_generation for 50 sequences of length 80.
```

## Batch Processing Tests

### Prompt 17: Batch Structure Analysis
```
Process multiple PDB files in batch: submit_batch_structure_analysis with input_files=['examples/data/sample_rna.pdb'] (since we only have one test file for now).
```

### Prompt 18: Batch Inverse Folding
```
Submit batch inverse folding using submit_batch_inverse_folding for the file examples/data/sample_rna.pdb with n_samples=2.
```

### Prompt 19: Monitor Batch Job
```
Check the status of the batch job [batch_job_id] and show progress updates.
```

## End-to-End Scenarios

### Prompt 20: Full Analysis Workflow
```
Perform a complete RNA analysis workflow:
1. First validate the PDB file examples/data/sample_rna.pdb
2. Then analyze its structure using analyze_rna_structure
3. Finally generate sequences using the minimal inverse folding approach
4. Summarize all results
```

### Prompt 21: Comparison Analysis
```
Compare two approaches for sequence generation:
1. Use generate_rna_sequences to create 3 sequences of length 40
2. Use inverse_fold_rna_minimal on examples/data/sample_rna.pdb to generate 3 sequences
3. Compare and summarize the differences between the approaches
```

### Prompt 22: Error Recovery Scenario
```
Submit a structure analysis job. If it fails, show me the error log using get_job_log and suggest what might be wrong. If it succeeds, show me the results.
```

### Prompt 23: Progressive Complexity
```
Start with simple sequence generation (5 sequences, length 20), then gradually increase complexity by submitting a job with 30 sequences of length 100. Monitor both and compare results.
```

### Prompt 24: Resource Management
```
Submit multiple small jobs in sequence:
1. Submit sequence generation (10 sequences)
2. Submit structure analysis for our test PDB
3. List all jobs and show their status
4. Get results from completed jobs
5. Clean up by showing logs from any failed jobs
```

## Example Data Tests

### Prompt 25: Explore Example Data
```
Use get_example_data to see what example files are available and then run appropriate analysis on each file type found.
```

## Edge Cases and Stress Tests

### Prompt 26: Large Parameters
```
Test the limits: try generating 100 RNA sequences of length 200 using the sync tool generate_rna_sequences. If it fails or takes too long, use the submit version instead.
```

### Prompt 27: Multiple Job Management
```
Submit 3 different jobs simultaneously:
1. Sequence generation
2. Structure analysis
3. Inverse folding
Then monitor all three until completion and collect results.
```

### Prompt 28: Invalid Job Operations
```
Test error handling for job operations:
1. Try to get status of non-existent job 'fake_job_123'
2. Try to cancel a non-existent job
3. Try to get results from a job that hasn't completed
```

## Integration Testing

### Prompt 29: Cross-Tool Workflow
```
Create a complete pipeline:
1. Generate RNA sequences using generate_rna_sequences
2. Save the sequences to a file
3. Use the minimal inverse folding tool to analyze the generated sequences
4. Compare the original and processed results
```

### Prompt 30: Performance Comparison
```
Compare sync vs submit approaches:
1. Use generate_rna_sequences (sync) to generate 20 sequences
2. Use submit_sequence_generation (async) to generate 20 sequences
3. Compare execution time, results quality, and resource usage
```