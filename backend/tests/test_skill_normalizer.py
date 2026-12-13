
from app.services.skill_normalizer import normalize_skill


def test_skill_normalization():
    cases = {
        "JS": "javascript",
        "NodeJS": "node.js",
        "Node.js": "node.js",
        "GoLang": "go",
        "Postgres": "postgresql",
        "sklearn": "scikit-learn",
        "React.js": "react",
        "PyTorch": "pytorch",
        "K8s": "kubernetes",
        "Java": "java",
        "JavaScript": "javascript",
        "React Native": "react native",
    }

    for original, expected in cases.items():
        assert normalize_skill(original) == expected
