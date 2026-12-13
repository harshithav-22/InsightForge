import re
import numpy as np
import pandas as pd

from sklearn.feature_extraction.text import TfidfVectorizer, ENGLISH_STOP_WORDS
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.feature_extraction.text import CountVectorizer

from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

import nltk
from nltk.stem import WordNetLemmatizer


# ---------------------------------------
# NLTK RESOURCES
# ---------------------------------------

for resource in ["wordnet", "omw-1.4"]:
    try:
        nltk.download(resource, quiet=True)
    except Exception:
        pass

lemmatizer = WordNetLemmatizer()
sentiment_analyzer = SentimentIntensityAnalyzer()


# ---------------------------------------
# STOPWORDS
# ---------------------------------------

STOP_WORDS = set(ENGLISH_STOP_WORDS) - {
    "no", "not", "nor", "never", "none", "nothing"
}


# ---------------------------------------
# COLUMN DETECTION
# ---------------------------------------

TEXT_COLUMN_NAMES = [
    "review", "reviews", "review_text", "reviewtext",
    "comment", "comments", "feedback", "customer_feedback",
    "description", "text", "content", "complaint", "complaints"
]

RATING_COLUMN_NAMES = [
    "rating", "ratings", "review_rating", "stars",
    "star_rating", "score", "overall_rating"
]


# ---------------------------------------
# LOAD DATASET
# ---------------------------------------

def load_dataset(filepath):

    extension = filepath.lower().split(".")[-1]

    if extension == "csv":
        return pd.read_csv(filepath)

    if extension in ["xlsx", "xls"]:
        return pd.read_excel(filepath)

    raise ValueError("Please upload a CSV or Excel file.")


# ---------------------------------------
# NORMALIZE COLUMN
# ---------------------------------------

def normalize_column_name(name):

    return re.sub(
        r"[^a-z0-9]",
        "",
        str(name).lower()
    )


# ---------------------------------------
# DETECT COLUMNS
# ---------------------------------------

def detect_columns(df):

    normalized_columns = {
        normalize_column_name(col): col
        for col in df.columns
    }

    text_column = None
    rating_column = None

    for name in TEXT_COLUMN_NAMES:

        normalized_name = normalize_column_name(name)

        if normalized_name in normalized_columns:

            text_column = normalized_columns[normalized_name]
            break

    if text_column is None:

        candidates = []

        for col in df.columns:

            if df[col].dtype == "object":

                values = df[col].dropna().astype(str)

                if len(values) > 0:

                    avg_length = values.str.len().mean()

                    unique_ratio = values.nunique() / len(values)

                    if avg_length >= 20 and unique_ratio > 0.3:

                        candidates.append((avg_length, col))

        if candidates:

            candidates.sort(reverse=True)

            text_column = candidates[0][1]

    for name in RATING_COLUMN_NAMES:

        normalized_name = normalize_column_name(name)

        if normalized_name in normalized_columns:

            candidate = normalized_columns[normalized_name]

            if pd.to_numeric(
                df[candidate],
                errors="coerce"
            ).notna().sum() > 0:

                rating_column = candidate
                break

    return text_column, rating_column


# ---------------------------------------
# TEXT CLEANING
# ---------------------------------------

def clean_text(text):

    if pd.isna(text):
        return ""

    text = str(text).lower()

    text = re.sub(
        r"http\S+|www\S+",
        "",
        text
    )

    text = re.sub(
        r"[^a-z\s]",
        " ",
        text
    )

    words = text.split()

    cleaned_words = []

    for word in words:

        if word not in STOP_WORDS and len(word) > 2:

            try:
                word = lemmatizer.lemmatize(word)

            except LookupError:
                pass

            cleaned_words.append(word)

    return " ".join(cleaned_words)


# ---------------------------------------
# SENTIMENT ANALYSIS
# ---------------------------------------

def analyse_sentiment(text):

    if pd.isna(text) or not str(text).strip():

        return {
            "sentiment": "Neutral",
            "sentiment_score": 0.0
        }

    scores = sentiment_analyzer.polarity_scores(
        str(text)
    )

    compound = scores["compound"]

    if compound >= 0.05:

        sentiment = "Positive"

    elif compound <= -0.05:

        sentiment = "Negative"

    else:

        sentiment = "Neutral"

    return {
        "sentiment": sentiment,
        "sentiment_score": round(compound, 3)
    }


# ---------------------------------------
# SENTIMENT SUMMARY
# ---------------------------------------

def get_sentiment_summary(data):

    counts = data["sentiment"].value_counts()

    total = len(data)

    summary = []

    for sentiment in ["Positive", "Neutral", "Negative"]:

        count = int(counts.get(sentiment, 0))

        percentage = round(
            (count / total) * 100,
            2
        ) if total else 0

        summary.append({
            "sentiment": sentiment,
            "count": count,
            "percentage": percentage
        })

    return summary


# ---------------------------------------
# NEGATIVE REVIEW EXTRACTION
# ---------------------------------------

def extract_negative_reviews(data, text_column, limit=10):

    negative_reviews = data[
        data["sentiment"] == "Negative"
    ].copy()

    negative_reviews = negative_reviews.sort_values(
        "sentiment_score",
        ascending=True
    )

    return negative_reviews[
        [text_column, "sentiment_score"]
    ].head(limit).to_dict("records")


# ---------------------------------------
# BIGRAM EXTRACTION
# ---------------------------------------

def extract_bigrams(texts, top_n=15):

    if len(texts) == 0:
        return []

    vectorizer = CountVectorizer(
        ngram_range=(2, 2),
        stop_words=None,
        max_features=1000
    )

    try:

        matrix = vectorizer.fit_transform(texts)

    except ValueError:

        return []

    counts = np.asarray(
        matrix.sum(axis=0)
    ).ravel()

    phrases = vectorizer.get_feature_names_out()

    results = sorted(
        zip(phrases, counts),
        key=lambda item: item[1],
        reverse=True
    )

    return [
        {
            "phrase": phrase,
            "count": int(count)
        }
        for phrase, count in results[:top_n]
    ]


# ---------------------------------------
# MAIN REVIEW ANALYSIS
# ---------------------------------------

def analyse_reviews(
    df,
    text_column,
    rating_column=None,
    min_rating=None,
    max_rating=None,
    number_of_clusters=None,
    max_reviews=5000
):

    if text_column not in df.columns:

        raise ValueError(
            "Selected review text column does not exist."
        )

    data = df.copy()

    # Remove missing reviews

    data = data[
        data[text_column].notna()
    ].copy()

    data[text_column] = data[text_column].astype(str)

    # Remove short reviews

    data = data[
        data[text_column].str.strip().str.len() >= 5
    ].copy()

    # Remove duplicates

    original_count = len(data)

    data = data.drop_duplicates(
        subset=[text_column]
    ).copy()

    duplicate_count = original_count - len(data)

    # Rating filtering

    rating_available = False

    if rating_column and rating_column in data.columns:

        rating_available = True

        data["_numeric_rating"] = pd.to_numeric(
            data[rating_column],
            errors="coerce"
        )

        if min_rating is not None:

            data = data[
                data["_numeric_rating"] >= min_rating
            ].copy()

        if max_rating is not None:

            data = data[
                data["_numeric_rating"] <= max_rating
            ].copy()

    if len(data) < 5:

        raise ValueError(
            "At least 5 valid reviews are required for analysis."
        )

    # Limit processing size

    if len(data) > max_reviews:

        data = data.sample(
            max_reviews,
            random_state=42
        ).copy()

    # ---------------------------------------
    # SENTIMENT ANALYSIS
    # ---------------------------------------

    sentiment_results = data[text_column].apply(
        analyse_sentiment
    )

    data["sentiment"] = sentiment_results.apply(
        lambda x: x["sentiment"]
    )

    data["sentiment_score"] = sentiment_results.apply(
        lambda x: x["sentiment_score"]
    )

    sentiment_summary = get_sentiment_summary(data)

    negative_reviews = extract_negative_reviews(
        data,
        text_column
    )

    average_sentiment = round(
        data["sentiment_score"].mean(),
        3
    )

    # ---------------------------------------
    # TEXT CLEANING
    # ---------------------------------------

    data["cleaned_review"] = data[text_column].apply(
        clean_text
    )

    data = data[
        data["cleaned_review"].str.strip().str.len() > 0
    ].copy()

    if len(data) < 5:

        raise ValueError(
            "Not enough meaningful review text after cleaning."
        )

    # ---------------------------------------
    # TF-IDF
    # ---------------------------------------

    vectorizer = TfidfVectorizer(
        ngram_range=(1, 2),
        max_features=5000,
        min_df=1,
        max_df=0.95
    )

    X = vectorizer.fit_transform(
        data["cleaned_review"]
    )

    if X.shape[1] < 2:

        raise ValueError(
            "Not enough unique words to discover review themes."
        )

    # ---------------------------------------
    # CLUSTER COUNT
    # ---------------------------------------

    if number_of_clusters is None:

        number_of_clusters = min(
            5,
            max(2, len(data) // 10)
        )

    number_of_clusters = max(
        2,
        min(number_of_clusters, len(data) - 1)
    )

    # ---------------------------------------
    # K-MEANS
    # ---------------------------------------

    model = KMeans(
        n_clusters=number_of_clusters,
        random_state=42,
        n_init=10
    )

    data["cluster"] = model.fit_predict(X)

    # ---------------------------------------
    # CLUSTER SUMMARY
    # ---------------------------------------

    feature_names = vectorizer.get_feature_names_out()

    cluster_summary = []

    for cluster_id in sorted(
        data["cluster"].unique()
    ):

        cluster_data = data[
            data["cluster"] == cluster_id
        ]

        cluster_matrix = X[
            data["cluster"].values == cluster_id
        ]

        mean_scores = np.asarray(
            cluster_matrix.mean(axis=0)
        ).ravel()

        top_indices = mean_scores.argsort()[-8:][::-1]

        top_terms = [
            feature_names[index]
            for index in top_indices
        ]

        cluster_summary.append({

            "cluster": int(cluster_id),

            "review_count": len(cluster_data),

            "percentage": round(
                len(cluster_data) / len(data) * 100,
                2
            ),

            "top_terms": top_terms,

            "examples": cluster_data[text_column].head(3).tolist()
        })

    # ---------------------------------------
    # BIGRAMS
    # ---------------------------------------

    bigrams = extract_bigrams(
        data["cleaned_review"].tolist()
    )

    # ---------------------------------------
    # SILHOUETTE SCORE
    # ---------------------------------------

    score = None

    if 2 <= data["cluster"].nunique() < len(data):

        sample_size = min(
            1000,
            len(data)
        )

        try:

            score = round(
                silhouette_score(
                    X,
                    data["cluster"],
                    sample_size=sample_size,
                    random_state=42
                ),
                3
            )

        except Exception:

            score = None

    # ---------------------------------------
    # FINAL RESULTS
    # ---------------------------------------

    return {

        "data": data,

        "summary": cluster_summary,

        "bigrams": bigrams,

        "total_reviews": len(data),

        "duplicates_removed": duplicate_count,

        "number_of_clusters": data["cluster"].nunique(),

        "silhouette_score": score,

        "tfidf_features": X.shape[1],

        "rating_available": rating_available,

        "sentiment_summary": sentiment_summary,

        "average_sentiment": average_sentiment,

        "negative_reviews": negative_reviews

    }