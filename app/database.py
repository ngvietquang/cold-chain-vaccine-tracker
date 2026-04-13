import json
from pathlib import Path


class JsonDatabase:
    def __init__(self, batches_path, logs_path):
        self.batches_path = Path(batches_path)
        self.logs_path = Path(logs_path)
        self.batches_path.parent.mkdir(parents=True, exist_ok=True)
        self.logs_path.parent.mkdir(parents=True, exist_ok=True)
        self._ensure_file(self.batches_path, [])
        self._ensure_file(self.logs_path, [])

    def _ensure_file(self, path, default_value):
        if not path.exists():
            self.save_json(path, default_value)

    def load_json(self, path, default_value):
        if not Path(path).exists():
            return default_value

        raw_content = Path(path).read_text(encoding="utf-8").strip()
        if not raw_content:
            return default_value

        return json.loads(raw_content)

    def save_json(self, path, data):
        Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    def get_batches(self):
        return self.load_json(self.batches_path, [])

    def replace_batches(self, batches):
        self.save_json(self.batches_path, batches)

    def get_batch(self, batch_id):
        for batch in self.get_batches():
            if batch.get("batchId") == batch_id:
                return batch
        return None

    def upsert_batch(self, batch_record):
        batches = self.get_batches()
        for index, batch in enumerate(batches):
            if batch.get("batchId") == batch_record.get("batchId"):
                batches[index] = batch_record
                self.replace_batches(batches)
                return batch_record

        batches.append(batch_record)
        self.replace_batches(batches)
        return batch_record

    def get_logs(self):
        return self.load_json(self.logs_path, [])

    def replace_logs(self, logs):
        self.save_json(self.logs_path, logs)

    def add_log(self, log_entry):
        logs = self.get_logs()
        logs.append(log_entry)
        self.replace_logs(logs)
        return log_entry

    def get_logs_for_batch(self, batch_id):
        return [log for log in self.get_logs() if log.get("batchId") == batch_id]
