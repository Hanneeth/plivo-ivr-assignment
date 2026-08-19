import plivo
import plivo.exceptions
import plivo.xml as plivoxml
from fastapi import FastAPI, Form, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from config import settings

app = FastAPI(
    title="Plivo IVR System",
    description="FastAPI service for Plivo IVR System with OTP Authentication",
    version="1.0.0",
)

# Allow CORS for local testing
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static directory for frontend
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def root():
    """Redirect root path to static frontend index.html"""
    return RedirectResponse(url="/static/index.html")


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


@app.post("/language-menu")
async def language_menu(
    request: Request,
    Digits: str | None = Form(default=None)
):
    """
    Level 1 IVR: Language Selection.
    Digits=1 -> English prompt & action-menu?lang=en
    Digits=2 -> Spanish prompt & action-menu?lang=es
    Invalid/Missing Digits -> Speak error + Re-present Language GetDigits prompt + Fallback Redirect
    """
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

    if raw_digits == "1":
        # English Selected -> Present Action Menu in English
        get_digits = plivoxml.GetDigitsElement(
            action=f"{settings.NGROK_BASE_URL}/action-menu?lang=en",
            method="POST",
            num_digits=1,
            timeout=15,
        )
        get_digits.add(
            plivoxml.SpeakElement(
                "Press 1 to hear a message, press 2 to speak to an associate."
            )
        )
        response.add(get_digits)
        response.add(
            plivoxml.SpeakElement("We did not receive any input. Please try again.")
        )
        response.add(
            plivoxml.RedirectElement(
                f"{settings.NGROK_BASE_URL}/action-menu?lang=en",
                method="POST"
            )
        )
    elif raw_digits == "2":
        # Spanish Selected -> Present Action Menu in Spanish
        get_digits = plivoxml.GetDigitsElement(
            action=f"{settings.NGROK_BASE_URL}/action-menu?lang=es",
            method="POST",
            num_digits=1,
            timeout=15,
        )
        get_digits.add(
            plivoxml.SpeakElement(
                "Presione 1 para escuchar un mensaje, presione 2 para hablar con un asociado.",
                language="es-ES"
            )
        )
        response.add(get_digits)
        response.add(
            plivoxml.SpeakElement(
                "No recibimos ninguna opcion. Por favor intente de nuevo.",
                language="es-ES"
            )
        )
        response.add(
            plivoxml.RedirectElement(
                f"{settings.NGROK_BASE_URL}/action-menu?lang=es",
                method="POST"
            )
        )
    else:
        # Invalid or missing Digits -> Speak error if invalid digit was entered + Re-present Language Menu
        if raw_digits:
            response.add(
                plivoxml.SpeakElement("Invalid selection, please try again.")
            )

        get_digits = plivoxml.GetDigitsElement(
            action=f"{settings.NGROK_BASE_URL}/language-menu",
            method="POST",
            num_digits=1,
            timeout=15,
        )
        get_digits.add(
            plivoxml.SpeakElement("Press 1 for English, Press 2 for Spanish.")
        )
        response.add(get_digits)
        response.add(
            plivoxml.SpeakElement("We did not receive any input. Please try again.")
        )
        response.add(
            plivoxml.RedirectElement(
                f"{settings.NGROK_BASE_URL}/language-menu",
                method="POST"
            )
        )

    return Response(content=response.to_string(), media_type="text/xml")


@app.post("/action-menu")
async def action_menu(
    request: Request,
    lang: str = Query(default="en"),
    Digits: str | None = Form(default=None)
):
    """
    Level 2 IVR: Action Selection.
    Reads Digits from form data and lang from query params (default 'en').
    Digits=1 -> Play audio message
    Digits=2 -> Dial live associate
    Invalid/Missing Digits -> Speak error in selected language + Re-present Action GetDigits prompt
    """
    if Digits is None:
        try:
            form_data = await request.form()
            Digits = form_data.get("Digits") or form_data.get("digits")
        except Exception:
            pass

    if Digits is None:
        Digits = request.query_params.get("Digits") or request.query_params.get("digits")

    raw_digits = (Digits or "").strip()
    selected_lang = (lang or "en").lower()

    response = plivoxml.ResponseElement()

    if raw_digits == "1":
        # Play audio message
        response.add(plivoxml.PlayElement(settings.AUDIO_URL))
    elif raw_digits == "2":
        # Connect to live associate
        dial = plivoxml.DialElement()
        dial.add(plivoxml.NumberElement(settings.ASSOCIATE_NUMBER))
        response.add(dial)
    else:
        # Invalid or missing Digits -> Re-present Action Menu in selected language
        if selected_lang == "es":
            if raw_digits:
                response.add(
                    plivoxml.SpeakElement(
                        "Opcion invalida, por favor intente de nuevo.",
                        language="es-ES"
                    )
                )

            get_digits = plivoxml.GetDigitsElement(
                action=f"{settings.NGROK_BASE_URL}/action-menu?lang=es",
                method="POST",
                num_digits=1,
                timeout=15,
            )
            get_digits.add(
                plivoxml.SpeakElement(
                    "Presione 1 para escuchar un mensaje, presione 2 para hablar con un asociado.",
                    language="es-ES"
                )
            )
            response.add(get_digits)
            response.add(
                plivoxml.SpeakElement(
                    "No recibimos ninguna opcion. Por favor intente de nuevo.",
                    language="es-ES"
                )
            )
            response.add(
                plivoxml.RedirectElement(
                    f"{settings.NGROK_BASE_URL}/action-menu?lang=es",
                    method="POST"
                )
            )
        else:
            if raw_digits:
                response.add(
                    plivoxml.SpeakElement("Invalid selection, please try again.")
                )

            get_digits = plivoxml.GetDigitsElement(
                action=f"{settings.NGROK_BASE_URL}/action-menu?lang=en",
                method="POST",
                num_digits=1,
                timeout=15,
            )
            get_digits.add(
                plivoxml.SpeakElement(
                    "Press 1 to hear a message, press 2 to speak to an associate."
                )
            )
            response.add(get_digits)
            response.add(
                plivoxml.SpeakElement("We did not receive any input. Please try again.")
            )
            response.add(
                plivoxml.RedirectElement(
                    f"{settings.NGROK_BASE_URL}/action-menu?lang=en",
                    method="POST"
                )
            )

    return Response(content=response.to_string(), media_type="text/xml")
