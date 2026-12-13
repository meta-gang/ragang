import numpy as np

class CosineSimilarity:
    """Cosine similarity of two vectors."""
    @staticmethod
    def compute(vec1, vec2) -> float:
        """Compute the cosine similarity, rescaling first so extreme values stay finite.

        Args:
            vec1: One-dimensional vector.
            vec2: One-dimensional vector.

        Returns:
            Similarity between -1 and 1, or 0 when either vector is zero.
        """
        vec1 = np.asarray(vec1, dtype=np.float64)
        vec2 = np.asarray(vec2, dtype=np.float64)
        scale1 = np.max(np.abs(vec1))
        scale2 = np.max(np.abs(vec2))
        if scale1 == 0 or scale2 == 0:
            return 0.0
        left, right = vec1 / scale1, vec2 / scale2
        cosine = np.dot(left, right) / (np.linalg.norm(left) * np.linalg.norm(right))
        return float(np.clip(cosine, -1.0, 1.0))
