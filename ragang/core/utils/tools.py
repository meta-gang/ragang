import numpy as np

class CosineSimilarity:
    @staticmethod
    def compute(vec1, vec2) -> float:
        """
        두 벡터 간의 cosine similarity를 계산
        :param vec1: 1차원 벡터 (list or np.ndarray)
        :param vec2: 1차원 벡터 (list or np.ndarray)
        :return: cosine similarity 값 (float)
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
