
# src/agents/base_agent.py

import logging
from src.utils.result_collector import ResultsCollector
from src.utils.config import LOGGING_LEVEL, LOGGING_FORMAT

class BaseAgent:
    """
    A base class for all agents in the pipeline.
    """
    def __init__(self, results_collector: ResultsCollector):
        self.results_collector = results_collector
        self.logger = self._setup_logger()

    def _setup_logger(self):
        """Sets up a logger for the agent."""
        logging.basicConfig(level=LOGGING_LEVEL, format=LOGGING_FORMAT)
        logger = logging.getLogger(self.__class__.__name__)
        return logger

    def run(self, *args, **kwargs):
        """
        The main entry point for the agent. This method should be overridden by subclasses.
        """
        raise NotImplementedError("The run() method must be implemented by subclasses.")
