"""Register all application Blueprints grouped by domain."""


def register_blueprints(app):
    """Register public, student, opportunities, employer, and admin Blueprints."""
    # Public / general
    from .public.auth_controller import auth_bp
    from .public.main_controller import main_bp
    from .public.notification_controller import notification_bp
    from .public.account_controller import account_bp

    # Student
    from .student.application_controller import application_bp
    from .student.cv_controller import cv_bp
    from .student.recommendation_controller import recommendation_bp
    from .student.saved_opportunity_controller import saved_opportunity_bp
    from .student.student_profile_controller import student_bp

    # Opportunities
    from .opportunities.report_controller import report_bp
    from .opportunities.search_controller import search_bp

    # Employer
    from .employer.applicant_review_controller import applicant_review_bp
    from .employer.employer_profile_controller import employer_profile_bp
    from .employer.interview_controller import interview_bp
    from .employer.opportunity_controller import opportunity_bp

    # Admin
    from .admin.account_admin_controller import account_admin_bp
    from .admin.employer_approval_controller import employer_approval_bp
    from .admin.moderation_controller import moderation_bp
    from .admin.moderation_history_controller import moderation_history_bp

    blueprints = (
        main_bp,
        auth_bp,
        notification_bp,
        account_bp,
        student_bp,
        cv_bp,
        application_bp,
        saved_opportunity_bp,
        recommendation_bp,
        search_bp,
        report_bp,
        employer_profile_bp,
        opportunity_bp,
        applicant_review_bp,
        interview_bp,
        employer_approval_bp,
        account_admin_bp,
        moderation_bp,
        moderation_history_bp,
    )
    for blueprint in blueprints:
        app.register_blueprint(blueprint)
