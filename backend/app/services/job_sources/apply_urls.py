def default_application_url(source_platform: str | None, job_url: str) -> str:
    """Where the application form is, when it is not the job page itself."""

    # on Lever the form is at <job page>/apply
    if source_platform == "Lever" and not job_url.rstrip("/").endswith("/apply"):
        return job_url.rstrip("/") + "/apply"

    return job_url
