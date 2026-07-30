from app.tools.check_dependencies import check_slide_dependencies
from app.tools.get_slide_contents import get_slide_contents
from app.tools.search_slides import search_slides_by_topic
from app.tools.summarize_slides import summarize_slides

TOOLS = {
    "search_slides_by_topic": search_slides_by_topic,
    "check_slide_dependencies": check_slide_dependencies,
    "get_slide_contents": get_slide_contents,
    "summarize_slides": summarize_slides,
}
