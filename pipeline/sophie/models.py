"""Shapes Claude fills in (structured output) and the pipeline passes around."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

Store = Literal["amazon"]


class ProductPick(BaseModel):
    name: str = Field(description="Short product name as a reader would search it, e.g. 'Hand-stamped brass name necklace'. No brand trademarks unless the brand itself sells it.")
    why: str = Field(description="1-3 sentences on why it fits this reader. No claims of having owned or tested it.")
    store: Store = Field(description="Always 'amazon'.")
    search_query: str = Field(description="Search terms that find good listings of this item on that store.")
    price_hint: str = Field(description="Typical price band, e.g. '$25-$40'. Empty string if unsure.")
    catalog_id: str = Field(description="id of an item from the curated catalog if you used one, else empty string.")
    photo_query: str = Field(description="2-4 words to find a free stock photo of this kind of item, e.g. 'brass candle holders', 'linen throw pillow'. Generic item words, no brands.")
    photo_id: str = ""  # hand-picked stock photo ("pb123" = Pixabay 123), or "none" for no photo
    skip_if: str = Field(description="One short, honest catch: who should skip it or what to watch for, e.g. 'Skip if she has a nickel allergy' or 'Runs small; size up'.")


class ComparisonRow(BaseModel):
    pick: str = Field(description="Product name exactly as in the list.")
    best_for: str = Field(description="2-5 words, e.g. 'Minimalists', 'Last-minute buyers'.")
    price: str = Field(description="Approximate price band, e.g. '$25-$40'.")
    standout: str = Field(description="The one thing that sets it apart, 3-8 words.")


class Section(BaseModel):
    heading: str
    body_md: str = Field(description="Markdown body: short paragraphs, optional bullet lists. No headings inside.")
    products: list[ProductPick] = Field(description="Products featured in this section, in reading order. Empty for non-product sections.")
    photo_query: str = Field(description="Ideas posts only: a 2-5 word stock-photo search that shows this idea, e.g. 'green kitchen open shelves'. Scenes, no brands. Empty string for gift-guide posts.")
    photo_id: str = ""  # hand-picked stock photo ("pb123" = Pixabay 123), or "none" for no photo
    image_prompt: str = Field(description="Ideas posts only: a 25-60 word prompt for an AI image that shows exactly this idea in a real-looking room: the space, colors, materials, key pieces, camera angle and light. No text, logos, brand names or faces. Empty string for gift-guide posts.")


class FaqItem(BaseModel):
    q: str
    a: str


class PinVariant(BaseModel):
    overlay_text: str = Field(description="Text printed on the pin image. 3-9 words, punchy, readable on a phone.")
    title: str = Field(description="Pinterest pin title, up to 100 characters, keyword first.")
    description: str = Field(description="Pinterest description, 200-450 characters, natural keywords, no hashtags spam (max 3).")
    image_prompt: str = Field(description="Prompt for an image generator (e.g. ChatGPT) for this pin's background picture: vertical 2:3, a realistic styled interior or flat-lay scene matching this angle, natural light, warm palette, empty calm area in the top or bottom third for the title text. No text, letters, logos, brand names or recognizable people in the image.")


class Article(BaseModel):
    title: str
    slug: str = Field(description="URL slug, lowercase-hyphenated, 3-7 words, keyword first.")
    meta_description: str = Field(description="SEO meta description, 140-155 characters.")
    focus_keyword: str
    intro_md: str = Field(description="Intro in markdown, 80-150 words. Speaks to the reader's situation.")
    sections: list[Section]
    closing_md: str = Field(description="Short closing paragraph in markdown.")
    faq: list[FaqItem] = Field(description="2-4 FAQ items answering real search questions.")
    top_picks_md: str = Field(description="'Our top picks' box in markdown: 3 bullet points naming the best overall, best budget and most unique pick from the list, each with one sentence of reasoning. Opinionated, in the editors' voice.")
    comparison: list[ComparisonRow] = Field(description="Quick comparison table of the 5 strongest picks across different budgets and recipients.")
    editors_take_md: str = Field(description="A short 'Editor's take' paragraph (60-120 words) placed mid-article: a clear opinion on how to choose well in this category (what matters, what to skip), grounded in reasons, not invented personal stories.")
    photo_queries: list[str] = Field(description="3 stock-photo search queries (2-5 words each) for real photos that fit the article, e.g. 'valentines gift wrapping', 'cozy bedroom linen'. Scenes and moods, no brand names, no specific products.")
    image_prompts: list[str] = Field(description="3 prompts (25-60 words each) for AI images for the post. The first is the featured image: the hero scene of the whole post. The others are styled mood scenes for gift guides (a wrapped gift on a table, a cozy reading corner). Real-looking rooms and objects; never a specific branded product; no text, logos or faces.")
    review_notes: list[str] = Field(description="Facts, dates, prices or claims the human must verify before publishing.")
    pin_variants: list[PinVariant] = Field(description="6 distinct pin ideas for this post.")
    pinterest_board: str = Field(description="Best-fit Pinterest board name for this post.")


class EditResult(BaseModel):
    article: Article
    changes_summary: str = Field(description="2-4 sentences on what the edit changed.")


class TopicIdea(BaseModel):
    title: str
    category: str
    focus_keyword: str
    event: str = Field(description="Seasonal event it targets, or 'evergreen'.")
    publish_by: str = Field(description="ISO date by which it should be live, or empty for evergreen.")
    why: str


class TopicIdeas(BaseModel):
    ideas: list[TopicIdea]


class Draft(BaseModel):
    """What is saved in data/drafts/<id>.json."""
    topic_id: str
    article: Article
    edit_summary: str = ""
    wp_id: Optional[int] = None
    media: list[dict] = []
    product_media: dict[str, dict] = {}  # catalog_id -> uploaded product photo
    section_media: dict[int, dict] = {}
    pick_media: dict[int, dict] = {}  # product number on the page -> free stock photo for its card  # section index -> photo for that idea (ideas posts)
    wp_link: str = ""
    created_at: str
    pushed_at: str = ""
