from flask import (Blueprint, abort, flash, redirect, render_template,
                   request, session, url_for)

from ...models.employer_profile import EmployerProfile
from ...models.interview import (
    MODE_LABELS,
    MODES,
    Interview,
    InterviewStateError,
)
from ...repositories.application_repository import ApplicationRepository
from ...repositories.interview_repository import InterviewRepository
from ...services.auth_service import role_required
from ...services.notification_service import notify

interview_bp = Blueprint("interview", __name__)


def _employer_profile_or_redirect():
    profile = EmployerProfile.find_by_user_id(session["user_id"])
    if profile is None:
        flash("Create your organization profile before managing interviews.", "error")
        return None
    return profile


def _render_form(record, mode_action="schedule", interview=None, form=None,
                 errors=None, status_code=200):
    if form is None:
        form = {
            "scheduled_at": interview.scheduled_input_value() if interview else "",
            "mode": interview.mode if interview else "online",
            "meeting_details": (interview.meeting_details or "") if interview else "",
        }
    return render_template(
        "employer/interview_form.html",
        application=record["application"],
        opportunity=record["opportunity"],
        student_name=record["student_name"],
        mode_action=mode_action,
        interview=interview,
        form=form,
        errors=errors or {},
        modes=MODES,
        mode_labels=MODE_LABELS,
    ), status_code


@interview_bp.route("/employer/applications/<int:application_id>/interviews/new",
                    methods=["GET", "POST"])
@role_required("employer")
def schedule(application_id):
    profile = _employer_profile_or_redirect()
    if profile is None:
        return redirect(url_for("employer_profile.show_profile"))

    record = ApplicationRepository().find_detail_for_employer(
        application_id, profile.employer_profile_id
    )
    if record is None:
        abort(404)

    application = record["application"]
    if application.current_status != "shortlisted":
        flash("Interviews can only be scheduled for shortlisted applications.", "error")
        if request.method == "POST":
            return _render_form(
                record,
                mode_action="schedule",
                form={
                    "scheduled_at": request.form.get("scheduled_at", "").strip(),
                    "mode": request.form.get("mode", "online").strip(),
                    "meeting_details": request.form.get("meeting_details", "").strip(),
                },
                errors={"general": "Application must be Shortlisted to schedule an interview."},
                status_code=400,
            )
        return redirect(url_for("applicant_review.applicant_detail", application_id=application_id))

    if request.method == "GET":
        return _render_form(record, mode_action="schedule")

    form = {
        "scheduled_at": request.form.get("scheduled_at", "").strip(),
        "mode": request.form.get("mode", "").strip().lower(),
        "meeting_details": request.form.get("meeting_details", "").strip(),
    }
    ok, errors, parsed_dt, clean_details = Interview.validate(
        form["scheduled_at"], form["mode"], form["meeting_details"]
    )
    if not ok:
        flash(next(iter(errors.values())), "error")
        return _render_form(record, mode_action="schedule", form=form,
                            errors=errors, status_code=400)

    try:
        InterviewRepository().schedule(
            application_id=application.application_id,
            scheduled_at=parsed_dt,
            mode=form["mode"],
            meeting_details=clean_details,
        )
    except InterviewStateError as exc:
        flash(str(exc), "error")
        return _render_form(
            record, mode_action="schedule", form=form,
            errors={"general": str(exc)}, status_code=400,
        )

    student_user_id = record.get("student_user_id")
    if student_user_id:
        opp_title = record["opportunity"].title if record["opportunity"] else "your application"
        when_str = parsed_dt.strftime("%d %b %Y at %H:%M")
        notify(
            student_user_id,
            "interview_scheduled",
            f"Interview scheduled for {opp_title} on {when_str} ({MODE_LABELS[form['mode']]}).",
        )

    flash("Interview scheduled.", "success")
    return redirect(url_for("applicant_review.applicant_detail", application_id=application_id))


@interview_bp.route("/employer/interviews/<int:interview_id>/reschedule",
                    methods=["GET", "POST"])
@role_required("employer")
def reschedule(interview_id):
    profile = _employer_profile_or_redirect()
    if profile is None:
        return redirect(url_for("employer_profile.show_profile"))

    interview = InterviewRepository().get_by_id(interview_id)
    if interview is None:
        abort(404)

    record = ApplicationRepository().find_detail_for_employer(
        interview.application_id, profile.employer_profile_id
    )
    if record is None:
        abort(404)

    if interview.status != "scheduled":
        flash("Only a scheduled interview can be rescheduled.", "error")
        return redirect(
            url_for("applicant_review.applicant_detail",
                    application_id=interview.application_id)
        )

    if request.method == "GET":
        return _render_form(record, mode_action="reschedule", interview=interview)

    form = {
        "scheduled_at": request.form.get("scheduled_at", "").strip(),
        "mode": request.form.get("mode", "").strip().lower(),
        "meeting_details": request.form.get("meeting_details", "").strip(),
    }
    ok, errors, parsed_dt, clean_details = Interview.validate(
        form["scheduled_at"], form["mode"], form["meeting_details"]
    )
    if not ok:
        flash(next(iter(errors.values())), "error")
        return _render_form(record, mode_action="reschedule", interview=interview,
                            form=form, errors=errors, status_code=400)

    try:
        InterviewRepository().reschedule(
            interview_id=interview.interview_id,
            new_scheduled_at=parsed_dt,
            mode=form["mode"],
            meeting_details=clean_details,
        )
    except InterviewStateError as exc:
        flash(str(exc), "error")
        return _render_form(
            record, mode_action="reschedule", interview=interview,
            form=form, errors={"general": str(exc)}, status_code=400,
        )

    student_user_id = record.get("student_user_id")
    if student_user_id:
        opp_title = record["opportunity"].title if record["opportunity"] else "your application"
        when_str = parsed_dt.strftime("%d %b %Y at %H:%M")
        notify(
            student_user_id,
            "interview_changed",
            f"Your interview for {opp_title} was rescheduled to {when_str} ({MODE_LABELS[form['mode']]}).",
        )

    flash("Interview rescheduled.", "success")
    return redirect(
        url_for("applicant_review.applicant_detail",
                application_id=interview.application_id)
    )


@interview_bp.route("/employer/interviews/<int:interview_id>/cancel", methods=["POST"])
@role_required("employer")
def cancel(interview_id):
    profile = _employer_profile_or_redirect()
    if profile is None:
        return redirect(url_for("employer_profile.show_profile"))

    interview = InterviewRepository().get_by_id(interview_id)
    if interview is None:
        abort(404)

    record = ApplicationRepository().find_detail_for_employer(
        interview.application_id, profile.employer_profile_id
    )
    if record is None:
        abort(404)

    if interview.status != "scheduled":
        flash("Only a scheduled interview can be cancelled.", "error")
        return redirect(
            url_for("applicant_review.applicant_detail",
                    application_id=interview.application_id)
        )

    try:
        InterviewRepository().cancel(interview.interview_id)
    except InterviewStateError as exc:
        flash(str(exc), "error")
        return redirect(
            url_for("applicant_review.applicant_detail",
                    application_id=interview.application_id)
        )

    student_user_id = record.get("student_user_id")
    if student_user_id:
        opp_title = record["opportunity"].title if record["opportunity"] else "your application"
        notify(
            student_user_id,
            "interview_cancelled",
            f"Your scheduled interview for {opp_title} was cancelled.",
        )

    flash("Interview cancelled.", "success")
    return redirect(
        url_for("applicant_review.applicant_detail",
                application_id=interview.application_id)
    )
