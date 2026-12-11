# Two-to-three-minute demonstration script

Use a terminal in a fresh local extraction. Do not show real personal or institution source material, credentials, or unpublished contacts. The included fixture is synthetic and the expected audit result is rejection.

| Time | Screen / command | What to show and say |
|---|---|---|
| 0:00–0:20 | Project root; `python --version`; `python -m unittest discover -s tests -v` | Identify this as a standalone assessment prototype. Briefly show offline tests pass and the two live integrations are skipped because they need real dependencies/credentials. |
| 0:20–0:45 | `python -m mental_wellness_sop_pipeline demo --output .\demo_output` | Show provider `deterministic_mock`, 12 chapters completed and structured outputs. State explicitly that fixture evidence is synthetic. |
| 0:45–1:05 | Open `demo_output\SOP.md`, then `demo_output\sop.json` | Show chapter headings and readable filename/page/source ID citations; show structured sections/claims/source catalog. Do not describe heuristic quote checks as semantic validation. |
| 1:05–1:25 | Open `demo_output\audit.json` | Show score, hard-fail `synthetic_fixture_source_used_for_publication`, decision `reject`, and `requires_human_approval: true`. Say a mock run cannot produce an approved mental-health policy. |
| 1:25–1:55 | `python -m unittest tests.test_workflow.WorkflowTests.test_interrupt_persists_progress_and_resume_skips_completed_chapters -v` and `python -m unittest tests.test_assessment_scenarios.AssessmentScenarioTests.test_resume_rejects_configuration_changes_before_retrieval -v` | Show interruption recovery and incompatible evidence/model/config resume rejection. Completed chapters are preserved and not regenerated unnecessarily. |
| 1:55–2:20 | `python -m unittest tests.test_assessment_scenarios.AssessmentScenarioTests.test_section_only_synthetic_citation_hard_fails tests.test_assessment_scenarios.AssessmentScenarioTests.test_every_citation_requires_global_and_chapter_local_evidence -v` | Show independent audit rejects section-only synthetic evidence and prevents cross-chapter citation leakage when local evidence is empty. |
| 2:20–2:45 | `Get-Content .\docs\FINAL_VERIFICATION_REPORT.md -TotalCount 60` | Disclose exact skipped real integrations, package-index install block, unavailable 13th chapter source, and required human approval. End with README/manual setup instructions. |

If recording a non-Windows terminal, translate PowerShell display commands while keeping Python commands unchanged. Do not display a fabricated Git commit, hosted URL, real Groq success or real BGE/FAISS success. The demo script is a recording aid only; no video has been recorded and no URL is supplied.
