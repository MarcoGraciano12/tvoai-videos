"""
module: text_classifier.py

Text toxicity classifier using a multilingual transformer model.

date: June 02, 2026
"""

from transformers import pipeline
from collections.abc import Iterable
from logging import getLogger, Logger


class TextClassifier:
    """
    Classifies text as toxic or non-toxic using a pre-trained transformer model.
    """

    def __init__(self, threshold: float = 0.7, logger: Logger = None):
        """
        Loads the toxicity classifier model into memory.
        The model is loaded once and reused for all classifications.

        :param threshold: Minimum score to consider a text as toxic. Defaults to 0.7.
        :param logger: Optional logger instance.
        """
        self.__threshold = threshold
        self.__logger = logger or getLogger(self.__class__.__name__)
        self.__classifier = pipeline("text-classification", model="unitary/multilingual-toxic-xlm-roberta")

    @property
    def threshold(self) -> float:
        """
        Returns the current toxicity threshold.
        """
        return self.__threshold

    @threshold.setter
    def threshold(self, value: float):
        """
        Updates the toxicity threshold.

        :param value: New threshold value between 0.0 and 1.0.
        """
        self.__threshold = value

    def classify(self, *texts: str) -> list[dict]:
        """
        Classifies a batch of texts as toxic or non-toxic.

        :param texts: One or more strings to classify.
        :return: List of dicts with 'text' and 'target' (True if toxic, False otherwise).
        """
        try:
            results = self.__classifier(list(texts), batch_size=32)

            return [
                {"text": text, "target": result["score"] >= self.threshold}
                for text, result in zip(texts, results)
            ]
        except Exception as e:
            self.__logger.error("Failed to classify texts: %s", e)
            return []

    def classify_posts(self, items: Iterable[tuple[str, str]]) -> list[dict]:
        """
        Classifies a batch of texts as toxic or non-toxic.

        :param items: Iterable of tuples containing post ID and text.
        :return: List of dicts with 'id', 'text', and 'target'
                where target is True if toxic, False otherwise.
        """
        items = list(items)

        if not items:
            return []

        try:
            post_ids, texts = zip(*items)

            results = self.__classifier(list(texts), batch_size=32)

            return [
                {
                    "id": post_id,
                    "text": text,
                    "target": result["score"] >= self.threshold,
                }
                for post_id, text, result in zip(post_ids, texts, results)
            ]

        except Exception as e:
            self.__logger.error("Failed to classify texts: %s", e)
            return []
