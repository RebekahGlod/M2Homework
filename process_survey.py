import pandas as pd
import matplotlib.pyplot as plt
import os
import sys

# Determine the directory where the script is located
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# Define file paths relative to the script location
EXCEL_FILE = os.path.join(SCRIPT_DIR, "Grad Program Exit Survey Data (1).xlsx")
CSV_FILE = os.path.join(SCRIPT_DIR, "MAcc Exit Survey - April 2023_O.csv")
OUTPUT_CSV = os.path.join(SCRIPT_DIR, "course_rankings.csv")
OUTPUT_PNG = os.path.join(SCRIPT_DIR, "ranking_visualization.png")

def convert_excel_to_csv():
    # If CSV doesn't exist, create it from Excel
    if not os.path.exists(CSV_FILE):
        print(f"Converting {EXCEL_FILE} to {CSV_FILE}...")
        try:
            # Load the specific sheet
            # We must use openpyxl as engine since it's xlsx
            df = pd.read_excel(EXCEL_FILE, sheet_name="MAcc Exit Survey - April 2023_O", engine='openpyxl')
            df.to_csv(CSV_FILE, index=False)
            print("Conversion successful.")
        except Exception as e:
            print(f"Error converting Excel to CSV: {e}")
            sys.exit(1)
    else:
        print(f"{CSV_FILE} already exists. Using existing file.")

def load_data():
    print(f"Loading data from {CSV_FILE}...")
    try:
        # Load CSV, skipping row 1 (metadata). Row 0 is header.
        # This makes index 2 in the original file the first data row.
        df = pd.read_csv(CSV_FILE, header=0, skiprows=[1])
        return df
    except Exception as e:
        print(f"Error loading CSV: {e}")
        sys.exit(1)

def extract_course_info(column_name):
    # Example format:
    # "Please identify which MAcc CORE courses ... - Ranks - Most Beneficial - ACC 6100 ... - Rank"

    parts = column_name.split(" - ")
    if len(parts) < 4:
        return None

    question_text = parts[0]
    # The part before the last " - " seems to be the course name in the examples I saw.
    # Structure: [Question] - [Group?] - [Category] - [Course Name] - [Rank?]
    # My previous logic:
    # parts[-1] = "Rank"
    # parts[-2] = Course Name
    # parts[-3] = Category (Most Beneficial)
    # parts[-4] = Ranks

    # Let's verify with "Please identify ... - Ranks - Most Beneficial - ACC 6100 ... - Rank"
    # 0: Question
    # 1: Ranks
    # 2: Most Beneficial
    # 3: ACC 6100 ...
    # 4: Rank
    # So parts[-2] is indeed the course name.

    # But wait, is it always 5 parts?
    # "Please identify which MAcc CORE courses were the most and least beneficial to you?\n(Must drag and drop EACH course into your box of choice.) - Ranks - Neutral - ACC 6440 Partnership Tax - Rank"
    # Split by " - ":
    # 0: Question
    # 1: Ranks
    # 2: Neutral
    # 3: ACC 6440 ...
    # 4: Rank

    # So yes, parts[-2] is course name. parts[-3] is rank type.

    course_name_part = parts[-2]
    rank_type = parts[-3]

    course_type = None
    if "MAcc CORE" in question_text:
        course_type = "CORE"
    elif "MAcc Elective" in question_text:
        course_type = "Elective"

    if course_type and rank_type in ["Most Beneficial", "Least Beneficial", "Neutral"]:
        return {
            "course_name": course_name_part,
            "course_type": course_type,
            "rank_type": rank_type
        }
    return None

def process_data(df):
    course_stats = {}

    for col in df.columns:
        info = extract_course_info(col)
        if info:
            course_name = info["course_name"]
            rank_type = info["rank_type"]
            course_type = info["course_type"]

            if course_name not in course_stats:
                course_stats[course_name] = {
                    "Course Name": course_name,
                    "Course Type": course_type,
                    "Most Beneficial": 0,
                    "Least Beneficial": 0,
                    "Neutral": 0
                }

            # Count non-null values
            count = df[col].notna().sum()
            # Add to existing count (though usually we expect one column per course/type,
            # but if there are duplicates for some reason, we sum them)
            course_stats[course_name][rank_type] += count

    # Calculate Net Score
    results = []
    for course_name, stats in course_stats.items():
        net_score = stats["Most Beneficial"] - stats["Least Beneficial"]
        results.append({
            "Course Name": course_name,
            "Most Beneficial": stats["Most Beneficial"],
            "Least Beneficial": stats["Least Beneficial"],
            "Neutral": stats["Neutral"],
            "Net Score": net_score,
            "Course Type": stats["Course Type"]
        })

    return pd.DataFrame(results)

def generate_outputs(results_df):
    if results_df.empty:
        print("No results to generate outputs.")
        return

    # Save to CSV
    output_cols = ["Course Name", "Most Beneficial", "Neutral", "Least Beneficial", "Net Score"]
    output_df = results_df[output_cols].sort_values(by="Net Score", ascending=False)
    output_df.to_csv(OUTPUT_CSV, index=False)
    print(f"Created {OUTPUT_CSV}")

    # Visualization
    core_df = results_df[results_df["Course Type"] == "CORE"].sort_values(by="Net Score", ascending=True)

    if core_df.empty:
        print("No CORE courses found for visualization.")
        return

    # Prepare the data for the Diverging Stacked Bar
    df_plot = core_df.sort_values('Net Score')

    # Set the figure size
    fig, ax = plt.subplots(figsize=(12, 8))

    # Define colors
    colors = ['#ff9999', '#d3d3d3', '#99ff99'] # Red, Gray, Green
    categories = ['Least Beneficial', 'Neutral', 'Most Beneficial']

    # We center the chart by starting the 'Least Beneficial' at a negative offset
    left_start = -df_plot['Least Beneficial'] - (df_plot['Neutral'] / 2)

    # Plotting each segment
    for i, category in enumerate(categories):
        widths = df_plot[category]
        ax.barh(df_plot['Course Name'], widths, left=left_start, color=colors[i], label=category)
        left_start += widths

    # Add a vertical line at zero for balance
    ax.axvline(0, color='black', linestyle='--', linewidth=1)

    # Formatting
    ax.set_title('MAcc Course Sentiment: Most vs. Least Beneficial', fontsize=16)
    ax.set_xlabel('Number of Student Responses (Centered on Neutral)', fontsize=12)
    plt.legend(loc='upper right')
    plt.tight_layout()

    plt.savefig(OUTPUT_PNG)
    print(f"Created {OUTPUT_PNG}")

def main():
    convert_excel_to_csv()
    df = load_data()
    results_df = process_data(df)

    print(f"Processed {len(results_df)} courses.")
    print(results_df.head())

    generate_outputs(results_df)

if __name__ == "__main__":
    main()
