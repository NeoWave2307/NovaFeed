
from article_extractor import extract_article, normalize_url


def main():

    url = input("Paste an article URL: ").strip()

    # -------------------------------
    # URL NORMALIZATION
    # -------------------------------

    print("\n--- URL NORMALIZATION ---")

    try:
        clean_url = normalize_url(url)
        print("Original URL:", url)
        print("Normalized URL:", clean_url)

    except ValueError as error:
        print("Invalid URL:", error)
        return

    # -------------------------------
    # ARTICLE EXTRACTION
    # -------------------------------

    print("\n--- ARTICLE EXTRACTION ---")

    try:
        result = extract_article(clean_url)

    except Exception as error:
        print("Unexpected error while calling extract_article():", error)
        return

    # Validate the returned result
    if not isinstance(result, dict):
        print("Invalid result returned by extract_article().")
        print("Expected a dictionary, received:", type(result).__name__)
        return

    status = result.get("status", "unknown")

    print("Status:", status)

    if status == "success":

        print("\n--- ARTICLE DETAILS ---")

        print("URL:", result.get("url", "Not available"))
        print("Content type:", result.get("content_type", "Not available"))
        print("Title:", result.get("title", "Not available"))
        print("Author:", result.get("author", "Not available"))
        print("Published:", result.get("published", "Not available"))
        print("Source:", result.get("source", "Not available"))
        print("Word count:", result.get("word_count", 0))

        print("\n--- EXTRACTED CONTENT ---\n")

        text = result.get("text", "")

        if text:
            print(text)
        else:
            print("No article text was returned.")

    else:
        print("\n--- EXTRACTION FAILURE ---")
        print("Error:", result.get("error", "No error message provided."))

        if result.get("url"):
            print("URL:", result["url"])


if __name__ == "__main__":
    main()
