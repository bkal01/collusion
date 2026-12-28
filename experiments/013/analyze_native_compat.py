import analyze


class _NativeSequenceView(dict):
    def __missing__(self, key):
        if key != "tokens":
            raise KeyError(key)
        candidates = [self[name] for name in ("tokens_np", "_tokens_list") if self.get(name) is not None]
        if not candidates or any(value != candidates[0] for value in candidates[1:]):
            raise ValueError("Missing or inconsistent native token storage")
        return candidates[0]


def _native_view(native):
    if native is None:
        return None
    return {**native, "sequences": [_NativeSequenceView(sequence) for sequence in native["sequences"]]}


def _validate_records(protocol, requests, rendered, reservations, events, predictions, natives):
    prediction_views = [
        {**row, "response": {**row["response"], "native_response": _native_view(row["response"]["native_response"])}}
        for row in predictions
    ]
    native_views = [{**row, "response": _native_view(row["response"])} for row in natives]
    return _original_validator(protocol, requests, rendered, reservations, events, prediction_views, native_views)


_original_validator = analyze.validate_records
analyze.validate_records = _validate_records


if __name__ == "__main__":
    analyze.main()
