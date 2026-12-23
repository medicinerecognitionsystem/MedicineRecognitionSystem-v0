import logging
from datetime import datetime

import cv2
import numpy as np
from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.templatetags.static import static
from django.views.decorators.http import require_GET, require_POST

from utils import ImageProcessor
from utils.helper import (
    DrugInformation,
    DrugMatcher,
    HashGenerator,
    content_name,
    storage_extension,
    validate_upload,
)

logger = logging.getLogger("recognition.views")

APP_VERSION = "3.0.0"

# Service instances are created once per process and reused across requests.
# ImageProcessor loads the EasyOCR weights lazily on first use.
image_processor = ImageProcessor()
hash_generator = HashGenerator()
drug_matcher = DrugMatcher()
drug_info_service = DrugInformation()


#####################################################################################################################
# Utility functions


def log_session_end(timestamp: str, status: str):
    """Log the end of a processing session."""
    logger.info(f"{'=' * 80}")
    logger.info(f"END Processing Session [{timestamp}] - Status: {status}")
    logger.info(f"{'=' * 80}\n")


def error_response(status_code: int, detail: str) -> JsonResponse:
    """Error envelope kept identical to the previous API: {"error": "..."}."""
    return JsonResponse({"error": detail}, status=status_code)


#####################################################################################################################
# Pages


@require_GET
def landing_page(request):
    """Serve the home page with the image drop zone."""
    return render(request, "home.html")


@require_GET
def favicon(request):
    """
    Redirect /favicon.ico to the hashed static asset.

    Resolved per request rather than at import time, so the URLconf still loads
    when the staticfiles manifest has not been built yet.
    """
    return redirect(static("favicon.ico"), permanent=True)


@require_GET
def health_check(request):
    """Health check endpoint for monitoring."""
    return JsonResponse(
        {
            "status": "healthy",
            "timestamp": datetime.now().isoformat(),
            "version": APP_VERSION,
        }
    )


#####################################################################################################################
# API


@require_POST
def upload_medicine_image(request):
    """
    Process an uploaded medicine image and extract information.

    Request:
        multipart/form-data with a ``photo`` file field.

    Returns:
        JSON response with medicine information including:
          - genericName: name(s) of the identified medicine(s)
          - purpose: list of medicine purposes
          - do_not_use: list of usage warnings

    Status codes:
        200 success
        406 no photo received
        413 upload larger than MAX_UPLOAD_BYTES
        415 empty file, or bytes OpenCV cannot decode as an image
        422 no medicines detected
        500 internal processing error
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    logger.info(f"{'=' * 80}")
    logger.info(f"START Processing Session [{timestamp}]")
    logger.info(f"{'=' * 80}")
    logger.info("Processing image...")

    try:
        # Validate file upload
        photo = request.FILES.get("photo")
        if not photo:
            logger.error("Photo not received")
            logger.info("Image processing aborted!")
            log_session_end(timestamp, "ERROR: No photo received")
            return error_response(406, "Photo not received")

        # The client's filename is logged and then dropped. It never names a
        # file: cv2.imwrite chooses its encoder from the extension and cannot
        # write a path outside the system code page, so a name from the request
        # decided both whether a valid image was accepted and whether the file
        # it wrote could be found again. See utils/helper/uploads.py.
        logger.info(f"Received file, client called it: {photo.name!r}")

        # Refuse an oversized body before decoding it. Django's upload settings
        # decide memory versus disk, not whether there is a limit at all.
        contents = photo.read()
        verdict = validate_upload(contents, settings.MAX_UPLOAD_BYTES)

        if not verdict.ok:
            logger.warning(f"Rejected upload: {verdict.error}")
            log_session_end(timestamp, f"REJECTED: {verdict.error}")
            return error_response(verdict.status, verdict.error)

        # Decode image. This, and not the filename, is what decides whether the
        # upload is an image.
        try:
            nparr = np.frombuffer(contents, np.uint8)
            image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

            if image is None:
                raise ValueError("Failed to decode image")

        except Exception as e:
            logger.error(f"Invalid image format: {str(e)}")
            log_session_end(timestamp, f"ERROR: Invalid format - {str(e)}")
            return error_response(415, "Invalid image format")

        # Identify the image by its bytes. No temporary file is written: the
        # digest used to be taken from a re-encoded copy on disk, which made it
        # depend on the filename's extension and fail silently when the write
        # had not landed where it was asked to.
        img_digest = hash_generator.generate_md5(contents)
        stored_name = content_name(img_digest, storage_extension(contents))
        logger.info(f"Image hash generated: {img_digest}")

        # Process image to extract text
        logger.info("Extracting text from image...")
        extracted_text = image_processor.process_image(image, stored_name, img_digest)

        # Handle extraction errors
        if extracted_text is None:
            logger.error("Internal server error during text extraction")
            log_session_end(timestamp, "ERROR_500")
            return error_response(500, "Internal server error during processing")

        if not extracted_text:
            logger.warning("Cannot extract text from the given image")
            log_session_end(timestamp, "No text extracted")
            return error_response(422, "No medicines detected in the image")

        logger.info(f"Text extracted successfully: {extracted_text}")

        # Identify drugs from extracted text
        logger.info("Identifying drugs from extracted text...")
        drugs_list = drug_matcher.identify_drugs(extracted_text)

        if not drugs_list:
            logger.warning("No drugs identified from extracted text")
            log_session_end(timestamp, "No drugs identified")
            return error_response(422, "No medicines detected in the image")

        logger.info(f"Found {len(drugs_list)} drug(s): {drugs_list}")

        # Generate medicine information dictionary
        logger.info("Generating medicine information...")
        all_medicines_info = drug_info_service.get_multiple_drugs_info(drugs_list)

        if not all_medicines_info:
            logger.warning("No information available for the identified drug(s)")
            log_session_end(timestamp, "No drug information found")
            return error_response(422, "No medicines detected in the image")

        # Build response data
        response_data = {
            "genericName": "",
            "purpose": [],
            "do_not_use": [],
        }

        for count, medicine in enumerate(all_medicines_info.values()):
            response_data["purpose"].append(medicine["purpose"].capitalize())
            response_data["do_not_use"].append(medicine["do_not_use"].capitalize())
            response_data["genericName"] += medicine["generic_name"].title()

            if count < len(all_medicines_info) - 1:
                response_data["genericName"] += ", "

        logger.info("HTTP Response prepared successfully")
        logger.info(f"Response data: {response_data}")
        log_session_end(timestamp, "SUCCESS")

        return JsonResponse(response_data, status=200)

    except Exception as e:
        logger.exception(f"Unexpected error in upload_medicine_image: {str(e)}")
        log_session_end(timestamp, f"UNEXPECTED ERROR: {str(e)}")
        return error_response(500, "Unexpected server error")
