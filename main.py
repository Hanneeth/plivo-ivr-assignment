import plivo
import plivo.exceptions
import plivo.xml as plivoxml
from fastapi import FastAPI, Form, HTTPException, Query, Request, Response
from config import settings

app = FastAPI(
    title="Plivo IVR System",
    description="FastAPI service for Plivo IVR System with OTP Authentication",
    version="1.0.0",
)


@app.on_event("startup")
async def startup_event():
    print("Plivo IVR System initialized.")
    print(f"Base Tunnel URL: {settings.NGROK_BASE_URL}")


@app.post("/trigger-call")
async def trigger_call(
    request: Request,
    to: str | None = Query(
        default=None,
        description="Target phone number in E.164 format (e.g. +919876543210)"
    )
):
    """
    Triggers an outbound call using Plivo API.
    Target number can be passed via query parameter 'to', JSON body '{"to": "..."}',
    or fall back to the TO_NUMBER environment variable.
    """
    # 1. Determine target number (Query param > JSON body > Env Var)
    target_number = to

    if not target_number:
        content_type = request.headers.get("content-type", "")
        if "application/json" in content_type:
            try:
                body = await request.json()
                if isinstance(body, dict):
                    target_number = body.get("to")
            except Exception:
                pass

    if not target_number:
        target_number = settings.TO_NUMBER

    if not target_number or target_number == "+91XXXXXXXXXX":
        raise HTTPException(
            status_code=400,
            detail="Target phone number is required. Provide 'to' parameter or set TO_NUMBER in .env."
        )

    # 2. Construct answer_url using NGROK_BASE_URL
    answer_url = f"{settings.NGROK_BASE_URL}/answer"

    # 3. Call Plivo API to create call
    try:
        client = plivo.RestClient(settings.PLIVO_AUTH_ID, settings.PLIVO_AUTH_TOKEN)
        response = client.calls.create(
            from_=settings.PLIVO_FROM_NUMBER,
            to_=target_number,
            answer_url=answer_url,
            answer_method="POST",
        )

        plivo_details = {}
        for key in ["message", "request_uuid", "call_uuid", "api_id"]:
            if hasattr(response, key):
                val = getattr(response, key)
                plivo_details[key] = val

        return {
            "status": "success",
            "message": "Outbound call triggered successfully",
            "target_number": target_number,
            "answer_url": answer_url,
            "plivo_response": plivo_details or str(response)
        }

    except plivo.exceptions.PlivoRestError as e:
        raise HTTPException(
            status_code=400,
            detail=f"Plivo REST API Error: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to initiate call: {str(e)}"
        )


@app.post("/answer")
async def answer():
    """
    On call answer: Prompts caller for 4-digit OTP.
    Includes no-input fallback with Redirect back to /answer.
    """
    response = plivoxml.ResponseElement()

    # GetDigits element for 4-digit OTP
    get_digits = plivoxml.GetDigitsElement(
        action=f"{settings.NGROK_BASE_URL}/verify-otp",
        method="POST",
        num_digits=4,
        timeout=15,
    )
    get_digits.add(plivoxml.SpeakElement("Please enter your 4 digit OTP."))
    response.add(get_digits)

    # Fallback outside GetDigits (triggered on timeout / no input)
    response.add(plivoxml.SpeakElement("We did not receive any input. Please try again."))
    response.add(
        plivoxml.RedirectElement(
            f"{settings.NGROK_BASE_URL}/answer",
            method="POST"
        )
    )

    return Response(content=response.to_string(), media_type="text/xml")


@app.post("/verify-otp")
async def verify_otp(
    request: Request,
    Digits: str | None = Form(default=None)
):
    """
    Verifies 4-digit OTP submitted via DTMF input.
    Matches against OTP_CODE setting.
    Missing/empty Digits or incorrect OTP returns error Speak and Redirects to /answer.
    Successful OTP returns language menu GetDigits prompt.
    """
    # Handle missing or empty Digits safely (e.g. hit via Redirect)
    if Digits is None:
        try:
            form_data = await request.form()
            Digits = form_data.get("Digits") or form_data.get("digits")
        except Exception:
            pass

    if Digits is None:
        Digits = request.query_params.get("Digits") or request.query_params.get("digits")

    raw_digits = (Digits or "").strip()

    response = plivoxml.ResponseElement()

    # Check OTP match
    if raw_digits and raw_digits == settings.OTP_CODE:
        # OTP Matched -> Present Language Selection Menu
        get_digits = plivoxml.GetDigitsElement(
            action=f"{settings.NGROK_BASE_URL}/language-menu",
            method="POST",
            num_digits=1,
            timeout=15,
        )
        get_digits.add(plivoxml.SpeakElement("Press 1 for English, Press 2 for Spanish."))
        response.add(get_digits)
        response.add(plivoxml.SpeakElement("We did not receive any input. Please try again."))
        response.add(
            plivoxml.RedirectElement(
                f"{settings.NGROK_BASE_URL}/language-menu",
                method="POST"
            )
        )
    else:
        # OTP Mismatch / Missing / Invalid -> Speak Error + Redirect to /answer
        response.add(plivoxml.SpeakElement("Incorrect OTP, please try again."))
        response.add(
            plivoxml.RedirectElement(
                f"{settings.NGROK_BASE_URL}/answer",
                method="POST"
            )
        )

    return Response(content=response.to_string(), media_type="text/xml")
