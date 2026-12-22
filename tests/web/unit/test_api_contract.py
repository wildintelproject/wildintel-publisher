"""What every JSON route of the API keeps to, as in the other apps: it says what it answers, with a schema of ``Answer`` or
``ExactAnswer``, and a key it leaves out stays out."""
import typing

from fastapi.routing import APIRoute
from pydantic import BaseModel

from wildintel_publisher.shared.answers import Answer, ExactAnswer

# Not of Answer on purpose. A flow keeps the configurations it will publish with, and these schemas drop them. The rest are
# also what a request is made of, where a key they do not say must not be taken.
NOT_ANSWERS = {
    "FlowAnswer", "FlowTargetAnswer", "StepAnswer",
    "GalleryCard", "ModelCard", "ModelOrigin", "ModelTraining", "ModelEvaluation", "ModelUsage", "ModelInference", "ModelArtifact", "Grant", "Publication", "Contact", "ProductAuthor", "ProductLicense", "ProductPublisher", "Acquisition", "Privacy", "ProductContributor", "ProductRelatedWork", "Thumbnails",
}


def _routes(routes):
    for route in routes:
        if isinstance(route, APIRoute):
            yield route
        elif hasattr(route, "original_router"):
            yield from _routes(route.original_router.routes)


def _models(annotation, seen: set) -> set:
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        if annotation not in seen:
            seen.add(annotation)
            for field in annotation.model_fields.values():
                _models(field.annotation, seen)
    else:
        for argument in typing.get_args(annotation):
            _models(argument, seen)
    return seen


def _json_routes() -> list[APIRoute]:
    # Imported here, as in the other web tests: making the app sets the logging up, which must not happen while the tests are
    # collected (the tests of the command line run before these).
    from wildintel_publisher.web.main import app

    return [route for route in _routes(app.routes) if route.response_model is not None]


def test_there_are_routes_to_look_at():
    assert len(_json_routes()) > 80


def test_a_key_a_route_leaves_out_stays_out():
    assert [route.path for route in _json_routes() if not route.response_model_exclude_unset] == []


def test_every_answer_is_of_the_answer_schemas():
    plain = {model.__name__ for route in _json_routes() for model in _models(route.response_model, set())
             if not issubclass(model, (Answer, ExactAnswer))}

    assert plain == NOT_ANSWERS
