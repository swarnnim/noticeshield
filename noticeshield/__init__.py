"""NoticeShield: grounded multi-agent triage for student notices.

Pipeline: Extractor -> Verifier -> RiskRadar -> Planner.
Every extracted fact carries the exact source snippet it came from, and the
Verifier re-checks each fact against the source text before it is trusted.
"""

__version__ = "0.1.0"
