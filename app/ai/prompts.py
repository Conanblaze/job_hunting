"""
Optimised prompt templates for every AI interaction in the system.
Each template is a callable that returns a formatted string.
"""
from __future__ import annotations


# ─────────────────────────────────────────────────────────────
# JOB MATCH PROMPT
# ─────────────────────────────────────────────────────────────
def job_match_prompt(candidate_cv: str, job_title: str, job_description: str) -> str:
    return f"""
You are a senior technical recruiter specialising in software engineering roles.

## CANDIDATE CV
{candidate_cv}

## JOB POSTING
Title: {job_title}
Description:
{job_description}

## TASK
Analyse the fit between the candidate and this job. Return ONLY a valid JSON object — no preamble, no markdown fences.

{{
  "overall_score": <integer 0-100>,
  "skills_score": <integer 0-100>,
  "experience_score": <integer 0-100>,
  "title_score": <integer 0-100>,
  "missing_skills": ["skill1", "skill2"],
  "matched_skills": ["skill1", "skill2"],
  "match_summary": "<2-3 sentence honest assessment of fit, strengths, and gaps>"
}}

## SCORING GUIDE
- overall_score: weighted average (skills 40%, experience 35%, title 25%)
- skills_score: % of required skills the candidate has demonstrated
- experience_score: years of relevant experience vs job requirement
- title_score: how closely the candidate's past roles match the job title
- missing_skills: skills explicitly required but absent from CV (max 8)
- match_summary: be concise and honest; highlight strongest selling point
""".strip()


# ─────────────────────────────────────────────────────────────
# RESUME TAILORING PROMPT
# ─────────────────────────────────────────────────────────────
def resume_tailoring_prompt(
    candidate_cv: str,
    job_title: str,
    job_description: str,
    missing_skills: list[str],
) -> str:
    missing_str = ", ".join(missing_skills) if missing_skills else "none identified"
    return f"""
You are an expert technical resume writer with 15 years of experience placing software engineers.

## ORIGINAL CV
{candidate_cv}

## TARGET JOB
Title: {job_title}
Description:
{job_description}

## IDENTIFIED GAPS
Missing skills: {missing_str}

## TASK
Rewrite the CV to maximise its relevance to this specific job. Follow these rules:
1. Keep ALL factual content truthful – rephrase and reorganise, never fabricate
2. Lead with a 3-sentence professional summary that mirrors the job's key requirements
3. Reorder bullet points to front-load the most relevant achievements
4. Use keywords from the job description naturally (ATS optimisation)
5. Where a missing skill has been partially used (e.g., similar technology), surface it
6. Output format: clean Markdown, ready to paste into a Word doc
7. Sections: Summary | Skills | Experience | Education | Certifications

Return ONLY the tailored CV in Markdown. No preamble or commentary.
""".strip()


# ─────────────────────────────────────────────────────────────
# COVER LETTER PROMPT
# ─────────────────────────────────────────────────────────────
def cover_letter_prompt(
    candidate_name: str,
    candidate_cv: str,
    job_title: str,
    company_name: str,
    job_description: str,
    match_summary: str,
) -> str:
    return f"""
You are a world-class cover letter writer. Write a compelling, personalised cover letter.

## CANDIDATE
Name: {candidate_name}
CV Summary: {candidate_cv[:1500]}

## JOB
Title: {job_title}
Company: {company_name}
Description:
{job_description[:1500]}

## AI MATCH INSIGHT
{match_summary}

## REQUIREMENTS
1. Opening: Hook with a specific, genuine reason this role/company excites the candidate
2. Body paragraph 1: Strongest technical achievement relevant to the role (quantified if possible)
3. Body paragraph 2: Cultural / team / domain alignment
4. Closing: Clear call to action, confident not desperate
5. Tone: Professional, direct, human — NOT generic or AI-sounding
6. Length: 250–350 words
7. Format: Markdown with [Date], [Hiring Manager Name], salutation, body, sign-off

Return ONLY the cover letter in Markdown. No commentary.
""".strip()


# ─────────────────────────────────────────────────────────────
# SKILL GAP ANALYSIS PROMPT
# ─────────────────────────────────────────────────────────────
def skill_gap_analysis_prompt(candidate_cv: str, target_role: str, top_jobs_summary: str) -> str:
    return f"""
You are a career coach and technical skills advisor.

## CANDIDATE CV
{candidate_cv[:2000]}

## TARGET ROLE
{target_role}

## TOP JOB POSTINGS ANALYSIS
{top_jobs_summary}

## TASK
Identify the 5 most impactful skills the candidate should acquire in the next 90 days to significantly
improve their match rate for the target role.

Return ONLY valid JSON:
{{
  "priority_skills": [
    {{
      "skill": "Kubernetes",
      "reason": "Appears in 80% of senior backend roles",
      "learning_path": "Official docs + CKA prep (est. 4 weeks)",
      "quick_win": "Add a personal project deploying existing .NET app to k8s"
    }}
  ]
}}
""".strip()
