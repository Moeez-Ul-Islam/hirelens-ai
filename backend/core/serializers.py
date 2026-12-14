from rest_framework import serializers

from .models import Candidate, Evaluation, Job, JobMatch, Membership, Resume, Workspace


class WorkspaceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Workspace
        fields = ["id", "name", "slug", "created_at"]


class MembershipSerializer(serializers.ModelSerializer):
    workspace = WorkspaceSerializer(read_only=True)

    class Meta:
        model = Membership
        fields = ["id", "role", "workspace"]


class ResumeSerializer(serializers.ModelSerializer):
    has_file = serializers.SerializerMethodField()

    class Meta:
        model = Resume
        fields = ["id", "original_name", "parse_status",
                  "is_sample", "has_file", "created_at"]

    def get_has_file(self, obj):
        return bool(obj.file)


class EvaluationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Evaluation
        fields = ["id", "profile", "key_qualities", "strengths", "gaps", "risks",
                  "interview_questions", "method", "created_at"]


class CandidateSerializer(serializers.ModelSerializer):
    resumes = ResumeSerializer(many=True, read_only=True)
    latest_evaluation = serializers.SerializerMethodField()
    latest_match_score = serializers.SerializerMethodField()

    class Meta:
        model = Candidate
        fields = ["id", "name", "email", "phone", "headline", "status", "source",
                  "is_sample", "resumes", "latest_evaluation", "latest_match_score",
                  "created_at", "updated_at"]
        read_only_fields = ["id", "is_sample", "created_at", "updated_at"]

    def get_latest_evaluation(self, obj):
        evaluation = obj.evaluations.first()
        return EvaluationSerializer(evaluation).data if evaluation else None

    def get_latest_match_score(self, obj):
        match = obj.job_matches.order_by("-score").first()
        return match.score if match else None


class JobSerializer(serializers.ModelSerializer):
    class Meta:
        model = Job
        fields = ["id", "title", "description", "must_have_skills", "preferred_skills",
                  "min_experience_years", "education", "is_sample", "created_at", "updated_at"]
        read_only_fields = ["id", "is_sample", "created_at", "updated_at"]

    def validate_description(self, value):
        if len(value or "") > 20000:
            raise serializers.ValidationError("Description is too long.")
        return value

    def validate_min_experience_years(self, value):
        if value < 0 or value > 60:
            raise serializers.ValidationError("Experience must be between 0 and 60 years.")
        return value

    def validate_must_have_skills(self, value):
        return self._validate_skill_list(value)

    def validate_preferred_skills(self, value):
        return self._validate_skill_list(value)

    @staticmethod
    def _validate_skill_list(value):
        if value is None:
            return []
        if isinstance(value, str):
            value = [s.strip() for s in value.split(",") if s.strip()]
        if not isinstance(value, list) or not all(isinstance(s, str) for s in value):
            raise serializers.ValidationError("Must be a list of skill strings.")
        if len(value) > 50 or any(len(s) > 100 for s in value):
            raise serializers.ValidationError("Skill list is too large.")
        return [s.strip() for s in value if s.strip()]


class JobMatchSerializer(serializers.ModelSerializer):
    candidate_name = serializers.CharField(source="candidate.name", read_only=True)
    job_title = serializers.CharField(source="job.title", read_only=True)

    class Meta:
        model = JobMatch
        fields = ["id", "job", "job_title", "candidate", "candidate_name", "evaluation",
                  "score", "breakdown", "matched_skills", "partial_skills",
                  "missing_skills", "key_qualities", "created_at", "updated_at"]
