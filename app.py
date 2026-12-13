import os
import uuid
import traceback
import pandas as pd
import plotly.express as px

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    send_from_directory,
    flash
)

from review_mining import (
    load_dataset,
    detect_columns,
    analyse_reviews
)


# ---------------------------------------
# FLASK CONFIGURATION
# ---------------------------------------

app = Flask(__name__)

app.secret_key = "insightforge_secure_session_key"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
REPORT_FOLDER = os.path.join(BASE_DIR, "reports")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(REPORT_FOLDER, exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["REPORT_FOLDER"] = REPORT_FOLDER


# ---------------------------------------
# CHART STYLING
# ---------------------------------------

def style_chart(fig):

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(
            family="Arial",
            color="#E5E7EB"
        ),
        title_font=dict(
            size=20,
            color="#F9FAFB"
        ),
        margin=dict(
            l=30,
            r=30,
            t=60,
            b=30
        )
    )

    return fig


# ---------------------------------------
# HOME / UPLOAD PAGE
# ---------------------------------------

@app.route("/", methods=["GET", "POST"])
def index():

    if request.method == "POST":

        uploaded_file = request.files.get("file")

        if not uploaded_file or uploaded_file.filename == "":
            flash("Please select a dataset to upload.")
            return redirect(url_for("index"))

        allowed_extensions = {"csv", "xlsx", "xls"}

        extension = uploaded_file.filename.rsplit(".", 1)[-1].lower()

        if extension not in allowed_extensions:
            flash("Please upload a CSV, XLSX, or XLS file.")
            return redirect(url_for("index"))

        filename = str(uuid.uuid4()) + "." + extension

        filepath = os.path.join(
            app.config["UPLOAD_FOLDER"],
            filename
        )

        uploaded_file.save(filepath)

        try:

            df = load_dataset(filepath)

            if df is None or df.empty:
                flash("The uploaded dataset is empty.")
                return redirect(url_for("index"))

            detected_text, detected_rating = detect_columns(df)

            detected_columns = {
                "text": detected_text,
                "rating": detected_rating
            }

            session["uploaded_file"] = filename
            session["original_filename"] = uploaded_file.filename
            session["dataset_columns"] = list(df.columns)
            session["detected_columns"] = detected_columns
            session["dataset_rows"] = len(df)

            print("\n========== DATASET UPLOADED ==========")
            print("Filename:", uploaded_file.filename)
            print("Rows:", len(df))
            print("Columns:", list(df.columns))
            print("Detected Text Column:", detected_text)
            print("Detected Rating Column:", detected_rating)

            return redirect(url_for("configure"))

        except Exception:

            print("\nUPLOAD ERROR:")
            traceback.print_exc()

            flash("Unable to read dataset. Please check the file.")

            return redirect(url_for("index"))

    return render_template("index.html")


# ---------------------------------------
# ANALYSIS CONFIGURATION PAGE
# ---------------------------------------

@app.route("/configure", methods=["GET", "POST"])
def configure():

    if "uploaded_file" not in session:
        return redirect(url_for("index"))

    columns = session.get("dataset_columns", [])

    detected_columns = session.get(
        "detected_columns",
        {}
    )

    if request.method == "POST":

        print("\n========== CONFIGURATION FORM SUBMITTED ==========")
        print("Form Data:", request.form)

        text_column = request.form.get("text_column")

        rating_column = request.form.get("rating_column") or None

        min_rating = request.form.get("min_rating") or 1
        max_rating = request.form.get("max_rating") or 5

        number_of_clusters = request.form.get(
            "number_of_clusters",
            request.form.get("clusters", 5)
        )

        try:

            min_rating = float(min_rating)
            max_rating = float(max_rating)

            number_of_clusters = int(number_of_clusters)

            if number_of_clusters < 2 or number_of_clusters > 15:

                flash("Number of themes must be between 2 and 15.")

                return redirect(url_for("configure"))

            if min_rating > max_rating:

                flash("Minimum rating cannot exceed maximum rating.")

                return redirect(url_for("configure"))

        except ValueError:

            flash("Please enter valid analysis settings.")

            return redirect(url_for("configure"))

        if text_column not in columns:

            flash("Please select a valid review text column.")

            return redirect(url_for("configure"))

        if rating_column and rating_column not in columns:

            flash("Please select a valid rating column.")

            return redirect(url_for("configure"))

        session["text_column"] = text_column
        session["rating_column"] = rating_column
        session["min_rating"] = min_rating
        session["max_rating"] = max_rating
        session["number_of_clusters"] = number_of_clusters

        print("Text Column:", text_column)
        print("Rating Column:", rating_column)
        print("Minimum Rating:", min_rating)
        print("Maximum Rating:", max_rating)
        print("Number of Clusters:", number_of_clusters)

        print("Redirecting to dashboard...")

        return redirect(url_for("dashboard"))

    return render_template(
        "analysis.html",
        columns=columns,
        detected_columns=detected_columns,
        detected_text=detected_columns.get("text"),
        detected_rating=detected_columns.get("rating"),
        dataset_rows=session.get("dataset_rows", 0),
        dataset_name=session.get(
            "original_filename",
            "Uploaded Dataset"
        )
    )


# ---------------------------------------
# DASHBOARD
# ---------------------------------------

@app.route("/dashboard")
def dashboard():

    if "uploaded_file" not in session:
        return redirect(url_for("index"))

    filename = session.get("uploaded_file")

    filepath = os.path.join(
        app.config["UPLOAD_FOLDER"],
        filename
    )

    if not os.path.exists(filepath):

        flash("Uploaded dataset not found. Please upload it again.")

        return redirect(url_for("index"))

    text_column = session.get("text_column")
    rating_column = session.get("rating_column")

    min_rating = session.get("min_rating", 1)
    max_rating = session.get("max_rating", 5)

    number_of_clusters = session.get(
        "number_of_clusters",
        5
    )

    print("\n========== DASHBOARD ANALYSIS STARTED ==========")
    print("Dataset:", filename)
    print("Text Column:", text_column)
    print("Rating Column:", rating_column)
    print("Clusters:", number_of_clusters)

    try:

        df = load_dataset(filepath)

        results = analyse_reviews(
            df,
            text_column=text_column,
            rating_column=rating_column,
            min_rating=min_rating,
            max_rating=max_rating,
            number_of_clusters=number_of_clusters
        )

        print("Analysis completed successfully.")

    except Exception:

        print("\n========== ANALYSIS ERROR ==========")
        traceback.print_exc()

        flash("Analysis failed. Please check the terminal for details.")

        return redirect(url_for("configure"))

    # ---------------------------------------
    # BASIC RESULTS
    # ---------------------------------------

    total_reviews = results.get(
        "total_reviews",
        0
    )

    sentiment_summary = results.get(
        "sentiment_summary",
        []
    )

    sentiment_counts = {
        item["sentiment"].lower(): item["count"]
        for item in sentiment_summary
    }

    positive_count = sentiment_counts.get("positive", 0)
    negative_count = sentiment_counts.get("negative", 0)
    neutral_count = sentiment_counts.get("neutral", 0)

    if total_reviews > 0:

        positive_percentage = round(
            positive_count / total_reviews * 100,
            2
        )

        negative_percentage = round(
            negative_count / total_reviews * 100,
            2
        )

        neutral_percentage = round(
            neutral_count / total_reviews * 100,
            2
        )

    else:

        positive_percentage = 0
        negative_percentage = 0
        neutral_percentage = 0

    # ---------------------------------------
    # SENTIMENT PIE CHART
    # ---------------------------------------

    sentiment_df = pd.DataFrame({
        "Sentiment": [
            "Positive",
            "Negative",
            "Neutral"
        ],
        "Count": [
            positive_count,
            negative_count,
            neutral_count
        ]
    })

    sentiment_chart = px.pie(
        sentiment_df,
        names="Sentiment",
        values="Count",
        color="Sentiment",
        color_discrete_map={
            "Positive": "#22C55E",
            "Negative": "#EF4444",
            "Neutral": "#6366F1"
        },
        title="Customer Sentiment Distribution",
        hole=0.55
    )

    sentiment_chart.update_traces(
        textposition="inside",
        textinfo="percent+label",
        hovertemplate=(
            "<b>%{label}</b><br>"
            "Reviews: %{value}<br>"
            "Percentage: %{percent}"
            "<extra></extra>"
        )
    )

    sentiment_chart = style_chart(sentiment_chart)

    sentiment_chart_html = sentiment_chart.to_html(
        full_html=False,
        include_plotlyjs="cdn",
        config={
            "responsive": True,
            "displayModeBar": False
        }
    )

    # ---------------------------------------
    # THEME DISTRIBUTION CHART
    # ---------------------------------------

    summary_df = pd.DataFrame(
        results.get("summary", [])
    )

    if not summary_df.empty:

        theme_chart = px.bar(
            summary_df,
            x="review_count",
            y="cluster",
            orientation="h",
            color="review_count",
            color_continuous_scale=[
                "#6366F1",
                "#8B5CF6",
                "#22D3EE"
            ],
            title="Customer Review Theme Distribution",
            labels={
                "review_count": "Number of Reviews",
                "cluster": "Theme"
            }
        )

        theme_chart.update_layout(
            yaxis=dict(
                autorange="reversed",
                automargin=True
            ),
            coloraxis_showscale=False,
            height=420
        )

        theme_chart = style_chart(theme_chart)

        theme_chart_html = theme_chart.to_html(
            full_html=False,
            include_plotlyjs="cdn",
            config={
                "responsive": True,
                "displayModeBar": False
            }
        )

    else:

        theme_chart_html = ""

    # ---------------------------------------
    # BIGRAM CHART
    # ---------------------------------------

    bigram_df = pd.DataFrame(
        results.get("bigrams", [])
    )

    if not bigram_df.empty:

        bigram_df = bigram_df.sort_values(
            by="count",
            ascending=False
        ).head(10).copy()

        bigram_df["phrase"] = bigram_df["phrase"].astype(str)

        bigram_chart = px.bar(
            bigram_df,
            x="count",
            y="phrase",
            orientation="h",
            color="count",
            color_continuous_scale=[
                "#6366F1",
                "#8B5CF6",
                "#22D3EE"
            ],
            title="Top 10 Common Customer Phrases",
            labels={
                "count": "Number of Mentions",
                "phrase": "Customer Phrase"
            },
            text="count"
        )

        bigram_chart.update_traces(
            textposition="outside",
            textfont=dict(
                size=12,
                color="#E5E7EB"
            ),
            marker_line_width=0,
            hovertemplate=(
                "<b>%{y}</b><br>"
                "Mentioned %{x} times"
                "<extra></extra>"
            )
        )

        bigram_chart.update_layout(
            yaxis=dict(
                autorange="reversed",
                tickfont=dict(size=13),
                automargin=True
            ),
            xaxis=dict(
                title="Number of Mentions",
                showgrid=True,
                gridcolor="rgba(255,255,255,0.08)"
            ),
            coloraxis_showscale=False,
            bargap=0.45,
            height=480,
            margin=dict(
                l=25,
                r=45,
                t=65,
                b=35
            )
        )

        bigram_chart = style_chart(bigram_chart)

        bigram_chart_html = bigram_chart.to_html(
            full_html=False,
            include_plotlyjs="cdn",
            config={
                "responsive": True,
                "displayModeBar": False
            }
        )

    else:

        bigram_chart_html = ""

    # ---------------------------------------
    # SAVE REPORTS
    # ---------------------------------------

    reviews_report = "reviews_with_clusters.csv"
    themes_report = "theme_summary.csv"
    sentiment_report = "sentiment_summary.csv"

    results_data = results.get(
        "data",
        pd.DataFrame()
    )

    if isinstance(results_data, pd.DataFrame):

        results_data.to_csv(
            os.path.join(
                app.config["REPORT_FOLDER"],
                reviews_report
            ),
            index=False
        )

    summary_records = results.get(
        "summary",
        []
    )

    summary_export_df = pd.DataFrame(
        summary_records
    ).copy()

    if not summary_export_df.empty:

        for column in summary_export_df.columns:

            summary_export_df[column] = summary_export_df[
                column
            ].apply(
                lambda value: " | ".join(value)
                if isinstance(value, list)
                else value
            )

        summary_export_df.to_csv(
            os.path.join(
                app.config["REPORT_FOLDER"],
                themes_report
            ),
            index=False
        )

    sentiment_df.to_csv(
        os.path.join(
            app.config["REPORT_FOLDER"],
            sentiment_report
        ),
        index=False
    )

    # ---------------------------------------
    # NEGATIVE REVIEWS
    # ---------------------------------------

    negative_reviews = results.get(
        "negative_reviews",
        []
    )

    # ---------------------------------------
    # RENDER DASHBOARD
    # ---------------------------------------

    try:

        return render_template(
            "dashboard.html",
            results=results,
            total_reviews=total_reviews,
            positive_count=positive_count,
            negative_count=negative_count,
            neutral_count=neutral_count,
            positive_percentage=positive_percentage,
            negative_percentage=negative_percentage,
            neutral_percentage=neutral_percentage,
            sentiment_chart_html=sentiment_chart_html,
            theme_chart_html=theme_chart_html,
            bigram_chart_html=bigram_chart_html,
            negative_reviews=negative_reviews,
            summary_text_column=text_column,
            reviews_report=reviews_report,
            themes_report=themes_report,
            sentiment_report=sentiment_report
        )

    except Exception:

        print("\n========== DASHBOARD RENDER ERROR ==========")
        traceback.print_exc()

        flash("Dashboard rendering failed. Please check the terminal.")

        return redirect(url_for("configure"))


# ---------------------------------------
# DOWNLOAD REPORTS
# ---------------------------------------

@app.route("/download/<filename>")
def download(filename):

    allowed_reports = {
        "reviews_with_clusters.csv",
        "theme_summary.csv",
        "sentiment_summary.csv"
    }

    if filename not in allowed_reports:

        flash("Invalid report requested.")

        return redirect(url_for("dashboard"))

    return send_from_directory(
        app.config["REPORT_FOLDER"],
        filename,
        as_attachment=True
    )


# ---------------------------------------
# RUN APPLICATION
# ---------------------------------------

if __name__ == "__main__":

    app.run(debug=True)
