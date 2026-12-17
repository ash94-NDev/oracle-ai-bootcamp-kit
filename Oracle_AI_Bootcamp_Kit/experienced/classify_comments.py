"""Day 3 (experienced): classify and evaluate customer comments.

    python experienced/classify_comments.py

Compare baseline and refined prompts on the hand labels, then classify unique
comments using the prompt with higher exact-pair agreement. Invalid model
responses are retried and left unlabelled if they remain invalid.
"""
import json
import warnings
from pathlib import Path

import httpx
import ollama
import pandas as pd

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())
SOURCE = ROOT / "data" / "oracle_sh" / "supplementary_demographics.csv"
HAND_LABELS = ROOT / "eval" / "comment_hand_labels.csv"
OUTPUT = ROOT / "outputs" / "comments_labelled.csv"
MODEL = "llama3.2"
SENTIMENTS = ("positive", "neutral", "negative")
THEMES = ("price", "privacy", "affinity card", "service", "other")
SCHEMA = {
    "type": "object",
    "required": ["sentiment", "theme"],
    "additionalProperties": False,
    "properties": {
        "sentiment": {"type": "string", "enum": list(SENTIMENTS)},
        "theme": {"type": "string", "enum": list(THEMES)},
    },
}
BASELINE_PROMPT = "Classify this customer comment:\n{comment}"
REFINED_PROMPT = (
    "Classify the customer's expressed sentiment and primary theme. "
    "Sentiment is positive for praise, negative for dissatisfaction, and neutral "
    "for a question or request without a clear positive or negative opinion. "
    "Choose one theme: price for cost or discounts; privacy for personal data or "
    "intrusion; affinity card for the card or its use as the main topic; service "
    "for staff, service, returns or assistance; other for anything else. "
    "When several topics appear, choose the main concern, not merely a mentioned card. "
    "Return only the requested JSON.\nComment:\n{comment}"
)


def column_name(frame, name):
    matches = [column for column in frame.columns if column.casefold() == name.casefold()]
    if len(matches) != 1:
        raise ValueError(f"Expected one {name!r} column, found {len(matches)}")
    return matches[0]


def comment_keys(values):
    return values.astype(str).str.strip()


def classify_comment(comment, prompt):
    messages = [{"role": "user", "content": prompt.format(comment=comment)}]
    for attempt in range(2):
        try:
            response = ollama.chat(
                model=MODEL,
                format=SCHEMA,
                options={"temperature": 0},
                messages=messages,
            )
        except (ConnectionError, httpx.TransportError, ollama.ResponseError) as exc:
            raise RuntimeError(
                f"Ollama or model {MODEL!r} is unavailable; start Ollama and verify the model: {exc}"
            ) from exc

        content = response.message.content
        try:
            parsed = json.loads(content)
            if not isinstance(parsed, dict):
                raise ValueError("JSON response is not an object")
            sentiment = parsed.get("sentiment")
            theme = parsed.get("theme")
            if not isinstance(sentiment, str) or not isinstance(theme, str):
                raise ValueError("sentiment and theme must be strings")
            sentiment, theme = sentiment.strip().casefold(), theme.strip().casefold()
            if sentiment not in SENTIMENTS or theme not in THEMES:
                raise ValueError(f"Unsupported labels: sentiment={sentiment!r}, theme={theme!r}")
            return {"sentiment": sentiment, "theme": theme}
        except (TypeError, ValueError) as exc:
            if attempt == 0:
                messages.extend([
                    {"role": "assistant", "content": content or ""},
                    {"role": "user", "content": (
                        f"Invalid response ({exc}). Return a JSON object with only valid "
                        "sentiment and theme values from the requested schema."
                    )},
                ])
            else:
                warnings.warn(f"Comment left unlabelled after two invalid responses: {exc}")
    return None


def classify_unique(comments, prompt, description):
    unique = list(dict.fromkeys(comment for comment in comments if comment))
    print(f"\n{description}: {len(unique)} unique comments", flush=True)
    labels = {}
    for number, comment in enumerate(unique, start=1):
        labels[comment] = classify_comment(comment, prompt)
        print(f"  {number}/{len(unique)}: {'labelled' if labels[comment] else 'unlabelled'}", flush=True)
    return labels


def evaluate(hand_labels, comments_column, sentiment_column, theme_column, predictions):
    rows = []
    for _, row in hand_labels.iterrows():
        comment = row[comments_column].strip()
        expected_sentiment = row[sentiment_column].strip().casefold()
        expected_theme = row[theme_column].strip().casefold()
        prediction = predictions.get(comment)
        predicted_sentiment = prediction["sentiment"] if prediction else None
        predicted_theme = prediction["theme"] if prediction else None
        rows.append({
            "comment": comment,
            "expected_sentiment": expected_sentiment,
            "expected_theme": expected_theme,
            "predicted_sentiment": predicted_sentiment,
            "predicted_theme": predicted_theme,
            "sentiment_match": predicted_sentiment == expected_sentiment,
            "theme_match": predicted_theme == expected_theme,
        })
    result = pd.DataFrame(rows)
    result["pair_match"] = result["sentiment_match"] & result["theme_match"]
    return result


def print_evaluation(name, result):
    total = len(result)
    print(f"\n{name} hand-label evaluation ({total} rows):")
    for label, field in (
        ("Sentiment accuracy", "sentiment_match"),
        ("Theme accuracy", "theme_match"),
        ("Exact pair agreement", "pair_match"),
    ):
        correct = int(result[field].sum())
        print(f"  {label}: {correct}/{total} ({100 * correct / total:.1f}%)")
    mismatches = result[~result["pair_match"]]
    if mismatches.empty:
        print("  Mismatches: none")
    else:
        print("  Mismatches:")
        for row in mismatches.itertuples(index=False):
            print(f"  - {row.comment}")
            print(
                f"    expected: {row.expected_sentiment} / {row.expected_theme}; "
                f"predicted: {row.predicted_sentiment or 'unlabelled'} / {row.predicted_theme or 'unlabelled'}"
            )


def main():
    demo = pd.read_csv(SOURCE, dtype=str, keep_default_na=False)
    hand = pd.read_csv(HAND_LABELS, dtype=str, keep_default_na=False)
    comments_column = column_name(demo, "COMMENTS")
    affinity_column = column_name(demo, "AFFINITY_CARD")
    hand_comments = column_name(hand, "COMMENTS")
    hand_sentiment = column_name(hand, "sentiment")
    hand_theme = column_name(hand, "theme")
    if hand.empty:
        raise ValueError("The hand-label evaluation set is empty")
    if any(column.casefold() in ("sentiment", "theme") for column in demo.columns):
        raise ValueError("The input already contains a sentiment or theme column")
    for number, row in hand.iterrows():
        if (
            not row[hand_comments].strip()
            or row[hand_sentiment].strip().casefold() not in SENTIMENTS
            or row[hand_theme].strip().casefold() not in THEMES
        ):
            raise ValueError(f"Invalid hand label at CSV row {number + 2}")

    hand_keys = comment_keys(hand[hand_comments])
    baseline = classify_unique(hand_keys, BASELINE_PROMPT, "Baseline hand-label predictions")
    refined = classify_unique(hand_keys, REFINED_PROMPT, "Refined hand-label predictions")
    baseline_eval = evaluate(hand, hand_comments, hand_sentiment, hand_theme, baseline)
    refined_eval = evaluate(hand, hand_comments, hand_sentiment, hand_theme, refined)
    print_evaluation("Baseline", baseline_eval)
    print_evaluation("Refined", refined_eval)

    if refined_eval["pair_match"].sum() > baseline_eval["pair_match"].sum():
        chosen_name, chosen_prompt, predictions = "refined", REFINED_PROMPT, refined
    else:
        chosen_name, chosen_prompt, predictions = "baseline", BASELINE_PROMPT, baseline
    print(f"\nSelected prompt: {chosen_name} (higher exact-pair agreement; baseline wins ties)")
    print("Prompt selection and accuracy use the same hand labels; they are not independent validation.")

    keys = comment_keys(demo[comments_column])
    remaining = [key for key in keys.unique() if key and key not in predictions]
    predictions.update(classify_unique(remaining, chosen_prompt, "Remaining source comments"))
    if not any(predictions.get(key) for key in keys if key):
        raise RuntimeError("No source comments could be classified; no output was written")
    demo["sentiment"] = keys.map({
        key: value["sentiment"] for key, value in predictions.items() if value is not None
    })
    demo["theme"] = keys.map({
        key: value["theme"] for key, value in predictions.items() if value is not None
    })

    nonempty = keys.ne("")
    unlabelled = nonempty & demo["sentiment"].isna()
    print(f"\nRows: {len(demo)}; non-empty comments: {int(nonempty.sum())}; "
          f"unlabelled non-empty comments: {int(unlabelled.sum())}")
    print("\nTheme vs. sentiment (labelled comment rows):")
    print(pd.crosstab(demo["theme"], demo["sentiment"]).to_string())
    eligible = demo[demo["sentiment"].notna() & demo[affinity_column].str.strip().ne("")]
    print("\nSentiment by affinity card status (labelled rows, row-normalized):")
    print(pd.crosstab(eligible[affinity_column], eligible["sentiment"], normalize="index").round(4).to_string())
    print("\nLabelled row counts by affinity card status:")
    print(eligible[affinity_column].value_counts().sort_index().to_string())
    print("These descriptive comparisons do not establish card effects.")

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    demo.to_csv(OUTPUT, index=False)
    print(f"\nSaved {len(demo)} rows to {OUTPUT}")


if __name__ == "__main__":
    main()
