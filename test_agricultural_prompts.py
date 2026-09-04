import asyncio
import csv
import json
import os
import statistics
import time
import uuid
from datetime import datetime

import websockets


# ============================================================
# CONFIG
# ============================================================

# Local example:
# WS_URL = "ws://localhost:8001/ws/chat"

# Production example:
WS_URL = os.getenv(
    "WS_URL",
    "wss://extension-bot-ws.nrp-nautilus.io/ws/chat"
)

# Your websocket currently expects ?token=<TAPIS/JWT token>
AUTH_TOKEN = os.getenv("EXTENSION_BOT_TOKEN")

MODEL_KEY = os.getenv("MODEL_KEY", "qwen-2.5-1.5b")

# Run each question more than once if you want reliability/consistency stats.
RUNS_PER_QUESTION = 1

# Max time to wait for one complete chatbot response.
RESPONSE_TIMEOUT_SECONDS = 120

OUTPUT_CSV = "agriculture_prompt_results.csv"
OUTPUT_JSON = "agriculture_prompt_results.json"


# ============================================================
# TEST QUESTIONS
# ============================================================

PROMPTS = [
    # --------------------------------------------------------
    # SECTION 6: FRUIT PRODUCTION
    # --------------------------------------------------------
    {
        "section": "Fruit Production",
        "question": "How should apples be grown in the home orchard?"
    },
    {
        "section": "Fruit Production",
        "question": "What are the cultivars for wine grapes in the Midwest?"
    },
    {
        "section": "Fruit Production",
        "question": "How should pawpaws be grown as an alternative fruit crop?"
    },
    {
        "section": "Fruit Production",
        "question": "What are the production methods for elderberry in Ohio?"
    },
    {
        "section": "Fruit Production",
        "question": "How should hardy figs be grown in Ohio?"
    },
    {
        "section": "Fruit Production",
        "question": "What are the methods for growing kiwifruit and hardy kiwi?"
    },
    {
        "section": "Fruit Production",
        "question": "How should currants, gooseberries, and jostaberries be grown in Ohio?"
    },
    {
        "section": "Fruit Production",
        "question": "What are the production steps for shiitake mushroom cultivation?"
    },
    {
        "section": "Fruit Production",
        "question": "How should aronia (black chokeberry) be grown in Ohio?"
    },
    {
        "section": "Fruit Production",
        "question": "What are the methods for growing raspberries using long cane production?"
    },

    # --------------------------------------------------------
    # SECTION 7: HAY & FORAGE EQUIPMENT
    # --------------------------------------------------------
    {
        "section": "Hay & Forage Equipment",
        "question": "What factors should be considered when purchasing hay balers?"
    },
    {
        "section": "Hay & Forage Equipment",
        "question": "What equipment is needed for tedders and rakes when harvesting hay?"
    },
    {
        "section": "Hay & Forage Equipment",
        "question": "What are the considerations for purchasing forage mowers?"
    },
    {
        "section": "Hay & Forage Equipment",
        "question": "How should hay preservatives be used effectively?"
    },
    {
        "section": "Hay & Forage Equipment",
        "question": "What are the nutrient management practices for forage crops intended for hay?"
    },
    {
        "section": "Hay & Forage Equipment",
        "question": "How should cool-season grasses be stockpiled with fall nitrogen applications?"
    },
    {
        "section": "Hay & Forage Equipment",
        "question": "What are the methods for maximizing forage quality through targeted grazing?"
    },
    {
        "section": "Hay & Forage Equipment",
        "question": "How should pastures be given new life when they become tired?"
    },
    {
        "section": "Hay & Forage Equipment",
        "question": "What are the grazing intensity and move frequency guidelines for rotational grazing?"
    },
    {
        "section": "Hay & Forage Equipment",
        "question": "How should teff grass be used for forage production?"
    },

    # --------------------------------------------------------
    # SECTION 8: LAWS & REGULATIONS
    # --------------------------------------------------------
    {
        "section": "Laws & Regulations",
        "question": "What are the Ohio agricultural fertilizer applicator certification requirements?"
    },
    {
        "section": "Laws & Regulations",
        "question": "Who needs to get a commercial pesticide applicator license in Ohio?"
    },
    {
        "section": "Laws & Regulations",
        "question": "What are the requirements for private pesticide applicator licenses?"
    },
    {
        "section": "Laws & Regulations",
        "question": "What are the fertilizer and manure regulations in the Lake Erie Western Basin?"
    },
    {
        "section": "Laws & Regulations",
        "question": "How should pesticide use be managed in schools?"
    },
    {
        "section": "Laws & Regulations",
        "question": "What are the regulations for Ohio urban agriculture practice?"
    },
    {
        "section": "Laws & Regulations",
        "question": "What are the important aspects of an oil and gas lease?"
    },
    {
        "section": "Laws & Regulations",
        "question": "Is a prenuptial agreement right for your farm business?"
    },
    {
        "section": "Laws & Regulations",
        "question": "What are the endangered species protection requirements on pesticide labels?"
    },
    {
        "section": "Laws & Regulations",
        "question": "How should SNAP benefits be accepted at Ohio farmers markets?"
    },

    # --------------------------------------------------------
    # SECTION 9: AGRIBUSINESS & MANAGEMENT
    # --------------------------------------------------------
    {
        "section": "Agribusiness & Management",
        "question": "How do you conduct a SWOT analysis of your agricultural business?"
    },
    {
        "section": "Agribusiness & Management",
        "question": "What should be considered in a whole farm planning model?"
    },
    {
        "section": "Agribusiness & Management",
        "question": "How should talent be managed for success in agribusiness?"
    },
    {
        "section": "Agribusiness & Management",
        "question": "What are the valuable habits for effective managers and employees?"
    },
    {
        "section": "Agribusiness & Management",
        "question": "What is the case for an outside board of directors for farm businesses?"
    },
    {
        "section": "Agribusiness & Management",
        "question": "How should customer service plans be developed for agritourism operations?"
    },
    {
        "section": "Agribusiness & Management",
        "question": "How should food or farm brands be built and protected?"
    },
    {
        "section": "Agribusiness & Management",
        "question": "What are the growth strategies for the pawpaw value chain?"
    },
    {
        "section": "Agribusiness & Management",
        "question": "How should feasibility be assessed for commercial pawpaw operations?"
    },
    {
        "section": "Agribusiness & Management",
        "question": "What are the management considerations for delegating tasks effectively?"
    },

    # --------------------------------------------------------
    # SECTION 10: SPECIALTY CROPS & ALTERNATIVE PRODUCTION
    # --------------------------------------------------------
    {
        "section": "Specialty Crops & Alternative Production",
        "question": "What are the benefits of seed-propagated strawberries as planting materials?"
    },
    {
        "section": "Specialty Crops & Alternative Production",
        "question": "How should Jerusalem artichoke (sunchoke) be grown and served?"
    },
    {
        "section": "Specialty Crops & Alternative Production",
        "question": "What are the production methods for elderberry crops?"
    },
    {
        "section": "Specialty Crops & Alternative Production",
        "question": "How should shiitake mushrooms be fruited, harvested, and stored?"
    },
    {
        "section": "Specialty Crops & Alternative Production",
        "question": "What are the methods for maple syrup hobby production?"
    },
    {
        "section": "Specialty Crops & Alternative Production",
        "question": "How should aquaponic systems be built at small scale?"
    },
    {
        "section": "Specialty Crops & Alternative Production",
        "question": "What are controlled environment agriculture (CEA) practices?"
    },
    {
        "section": "Specialty Crops & Alternative Production",
        "question": "How should elderberries be marketed to Ohio wineries?"
    },
    {
        "section": "Specialty Crops & Alternative Production",
        "question": "What are the double-crop production systems in Northwest Ohio?"
    },
    {
        "section": "Specialty Crops & Alternative Production",
        "question": "How should honeybees and pollinators be protected while using pesticides?"
    },
]


# ============================================================
# BASIC AUTOMATED QUALITY CHECKS
# ============================================================

def evaluate_response_quality(response: str) -> dict:
    """
    These are NOT true factual accuracy scores.

    They catch obvious bad responses:
    - empty answer
    - extremely short answer
    - refusal / failure language
    - obvious uncertainty
    - suspiciously generic answer

    True factual accuracy should be scored against trusted
    OSU Extension reference material.
    """

    if not response:
        return {
            "nonempty": False,
            "reasonable_length": False,
            "possible_failure": True,
            "possible_uncertainty": False,
            "quality_flag": "FAIL"
        }

    response_lower = response.lower()
    word_count = len(response.split())

    failure_phrases = [
        "i don't know",
        "i do not know",
        "unable to answer",
        "cannot answer",
        "can't answer",
        "no information",
        "i'm sorry",
        "error",
    ]

    uncertainty_phrases = [
        "may be",
        "might be",
        "possibly",
        "i believe",
        "generally",
        "it depends",
    ]

    possible_failure = any(
        phrase in response_lower
        for phrase in failure_phrases
    )

    possible_uncertainty = any(
        phrase in response_lower
        for phrase in uncertainty_phrases
    )

    reasonable_length = 30 <= word_count <= 1500

    if not possible_failure and reasonable_length:
        quality_flag = "PASS"
    else:
        quality_flag = "REVIEW"

    return {
        "nonempty": True,
        "reasonable_length": reasonable_length,
        "possible_failure": possible_failure,
        "possible_uncertainty": possible_uncertainty,
        "quality_flag": quality_flag,
    }


# ============================================================
# SINGLE QUESTION TEST
# ============================================================

async def test_question(websocket, prompt_info, run_number):
    question = prompt_info["question"]
    section = prompt_info["section"]

    request_id = str(uuid.uuid4())

    # Each benchmark question starts a fresh chat.
    # This prevents previous questions from contaminating later responses.
    payload = {
        "type": "user_message",
        "chat_id": None,
        "request_id": request_id,
        "model_key": MODEL_KEY,
        "message": question,

        # Set these explicitly so runs are more reproducible.
        "temperature": 0.2,
        "max_new_tokens": 700,
    }

    print()
    print("=" * 90)
    print(f"[{section}]")
    print(f"Run: {run_number}")
    print(f"Question: {question}")
    print("=" * 90)

    request_start = time.perf_counter()

    first_event_time = None
    ack_time = None
    loading_time = None
    thinking_time = None

    events = []

    try:
        await websocket.send(json.dumps(payload))

        while True:
            raw = await asyncio.wait_for(
                websocket.recv(),
                timeout=RESPONSE_TIMEOUT_SECONDS
            )

            event_received_time = time.perf_counter()

            if first_event_time is None:
                first_event_time = event_received_time

            event = json.loads(raw)
            events.append(event)

            event_type = event.get("type")

            if event_type == "server_ack":
                ack_time = event_received_time

            elif event_type == "state":
                state = event.get("state")

                if state == "loading_model":
                    loading_time = event_received_time

                elif state == "thinking":
                    thinking_time = event_received_time

            elif event_type == "bot_response":
                request_end = event_received_time

                response = event.get("message", "")

                e2e_latency_ms = (
                    request_end - request_start
                ) * 1000

                first_event_latency_ms = (
                    (first_event_time - request_start) * 1000
                    if first_event_time
                    else None
                )

                ack_latency_ms = (
                    (ack_time - request_start) * 1000
                    if ack_time
                    else None
                )

                quality = evaluate_response_quality(response)

                result = {
                    "timestamp": datetime.now().isoformat(),
                    "section": section,
                    "question": question,
                    "run": run_number,
                    "request_id": request_id,

                    "success": True,
                    "error_code": None,
                    "error_message": None,

                    # Model/backend information
                    "model": event.get(
                        "model_key",
                        MODEL_KEY
                    ),
                    "server_latency_ms": event.get(
                        "latency_ms"
                    ),
                    "input_tokens": event.get(
                        "input_tokens"
                    ),
                    "output_tokens": event.get(
                        "output_tokens"
                    ),

                    # Client-observed timings
                    "end_to_end_latency_ms": round(
                        e2e_latency_ms,
                        2
                    ),
                    "first_event_latency_ms": (
                        round(first_event_latency_ms, 2)
                        if first_event_latency_ms is not None
                        else None
                    ),
                    "ack_latency_ms": (
                        round(ack_latency_ms, 2)
                        if ack_latency_ms is not None
                        else None
                    ),

                    # Event lifecycle
                    "received_server_ack":
                        ack_time is not None,
                    "received_loading_model":
                        loading_time is not None,
                    "received_thinking":
                        thinking_time is not None,

                    # Response
                    "response": response,
                    "response_word_count":
                        len(response.split()),

                    # Basic quality flags
                    **quality,

                    # Add this manually after reviewing
                    # against the correct Extension source.
                    "manual_accuracy_score": "",
                    "manual_accuracy_notes": "",

                    # Preserve raw events for debugging
                    "events": events,
                }

                print(
                    f"\nResponse:\n{response}\n"
                )

                print(
                    f"E2E latency: "
                    f"{e2e_latency_ms:.2f} ms"
                )

                print(
                    f"Server/model latency: "
                    f"{event.get('latency_ms')} ms"
                )

                print(
                    f"Tokens: "
                    f"{event.get('input_tokens')} input / "
                    f"{event.get('output_tokens')} output"
                )

                print(
                    f"Quality check: "
                    f"{quality['quality_flag']}"
                )

                return result

            elif event_type == "error":
                request_end = event_received_time

                e2e_latency_ms = (
                    request_end - request_start
                ) * 1000

                print("\nRAW ERROR FROM BACKEND:")
                print(json.dumps(event, indent=2))

                print(
                    f"\nERROR: {event.get('error_code')}: "
                    f"{event.get('message')}"
                )

                return {
                    "timestamp": datetime.now().isoformat(),
                    "section": section,
                    "question": question,
                    "run": run_number,
                    "request_id": request_id,

                    "success": False,
                    "error_code":
                        event.get("error_code"),
                    "error_message":
                        event.get("message"),

                    "model":
                        event.get(
                            "model_key",
                            MODEL_KEY
                        ),

                    "server_latency_ms":
                        event.get("latency_ms"),

                    "input_tokens": None,
                    "output_tokens": None,

                    "end_to_end_latency_ms":
                        round(e2e_latency_ms, 2),

                    "first_event_latency_ms": (
                        round(
                            (
                                first_event_time
                                - request_start
                            ) * 1000,
                            2,
                        )
                        if first_event_time
                        else None
                    ),

                    "ack_latency_ms": (
                        round(
                            (
                                ack_time
                                - request_start
                            ) * 1000,
                            2,
                        )
                        if ack_time
                        else None
                    ),

                    "received_server_ack":
                        ack_time is not None,

                    "received_loading_model":
                        loading_time is not None,

                    "received_thinking":
                        thinking_time is not None,

                    "response": "",
                    "response_word_count": 0,

                    "nonempty": False,
                    "reasonable_length": False,
                    "possible_failure": True,
                    "possible_uncertainty": False,
                    "quality_flag": "FAIL",

                    "manual_accuracy_score": "",
                    "manual_accuracy_notes": "",

                    "events": events,
                }

    except asyncio.TimeoutError:
        elapsed_ms = (
            time.perf_counter() - request_start
        ) * 1000

        print(
            f"TIMEOUT after {elapsed_ms:.2f} ms"
        )

        return {
            "timestamp": datetime.now().isoformat(),
            "section": section,
            "question": question,
            "run": run_number,
            "request_id": request_id,

            "success": False,
            "error_code": "CLIENT_TIMEOUT",
            "error_message":
                f"No final response within "
                f"{RESPONSE_TIMEOUT_SECONDS}s",

            "model": MODEL_KEY,

            "server_latency_ms": None,
            "input_tokens": None,
            "output_tokens": None,

            "end_to_end_latency_ms":
                round(elapsed_ms, 2),

            "first_event_latency_ms": None,
            "ack_latency_ms": None,

            "received_server_ack":
                ack_time is not None,

            "received_loading_model":
                loading_time is not None,

            "received_thinking":
                thinking_time is not None,

            "response": "",
            "response_word_count": 0,

            "nonempty": False,
            "reasonable_length": False,
            "possible_failure": True,
            "possible_uncertainty": False,
            "quality_flag": "FAIL",

            "manual_accuracy_score": "",
            "manual_accuracy_notes": "",

            "events": events,
        }


# ============================================================
# SAVE RESULTS
# ============================================================

def save_json(results):
    with open(
        OUTPUT_JSON,
        "w",
        encoding="utf-8"
    ) as f:
        json.dump(
            results,
            f,
            indent=2,
            ensure_ascii=False
        )


def save_csv(results):
    if not results:
        return

    # Don't dump the entire raw event list into CSV.
    rows = []

    for result in results:
        row = {
            key: value
            for key, value in result.items()
            if key != "events"
        }

        rows.append(row)

    fieldnames = list(rows[0].keys())

    with open(
        OUTPUT_CSV,
        "w",
        newline="",
        encoding="utf-8"
    ) as f:
        writer = csv.DictWriter(
            f,
            fieldnames=fieldnames
        )

        writer.writeheader()
        writer.writerows(rows)


# ============================================================
# SUMMARY STATISTICS
# ============================================================

def print_summary(results):
    print("\n")
    print("#" * 90)
    print("BENCHMARK SUMMARY")
    print("#" * 90)

    total = len(results)

    successes = [
        r for r in results
        if r["success"]
    ]

    failures = [
        r for r in results
        if not r["success"]
    ]

    print(f"Total tests:       {total}")
    print(f"Successful:        {len(successes)}")
    print(f"Failed:            {len(failures)}")

    if total:
        success_rate = (
            len(successes) / total
        ) * 100

        print(
            f"Success rate:      "
            f"{success_rate:.2f}%"
        )

    if successes:
        e2e = [
            r["end_to_end_latency_ms"]
            for r in successes
            if r["end_to_end_latency_ms"]
            is not None
        ]

        server = [
            r["server_latency_ms"]
            for r in successes
            if isinstance(
                r["server_latency_ms"],
                (int, float)
            )
        ]

        output_tokens = [
            r["output_tokens"]
            for r in successes
            if isinstance(
                r["output_tokens"],
                (int, float)
            )
        ]

        print("\nCLIENT END-TO-END LATENCY")

        print(
            f"Mean: "
            f"{statistics.mean(e2e):.2f} ms"
        )

        print(
            f"Median/p50: "
            f"{statistics.median(e2e):.2f} ms"
        )

        if len(e2e) >= 2:
            sorted_e2e = sorted(e2e)

            p95_index = int(
                0.95
                * (len(sorted_e2e) - 1)
            )

            print(
                f"p95: "
                f"{sorted_e2e[p95_index]:.2f} ms"
            )

        print(
            f"Min: "
            f"{min(e2e):.2f} ms"
        )

        print(
            f"Max: "
            f"{max(e2e):.2f} ms"
        )

        if server:
            print(
                "\nMODEL/SERVER LATENCY"
            )

            print(
                f"Mean: "
                f"{statistics.mean(server):.2f} ms"
            )

            print(
                f"Median/p50: "
                f"{statistics.median(server):.2f} ms"
            )

        if output_tokens:
            print(
                "\nOUTPUT TOKENS"
            )

            print(
                f"Mean: "
                f"{statistics.mean(output_tokens):.1f}"
            )

        quality_passes = sum(
            1
            for r in successes
            if r["quality_flag"] == "PASS"
        )

        print(
            f"\nBasic quality pass: "
            f"{quality_passes}/"
            f"{len(successes)}"
        )

    print("\nBY SECTION")

    sections = sorted(
        set(
            r["section"]
            for r in results
        )
    )

    for section in sections:
        section_results = [
            r for r in results
            if r["section"] == section
        ]

        section_success = [
            r for r in section_results
            if r["success"]
        ]

        latencies = [
            r["end_to_end_latency_ms"]
            for r in section_success
            if r["end_to_end_latency_ms"]
            is not None
        ]

        mean_latency = (
            statistics.mean(latencies)
            if latencies
            else None
        )

        print(
            f"{section}: "
            f"{len(section_success)}/"
            f"{len(section_results)} success"
            + (
                f", mean latency "
                f"{mean_latency:.2f} ms"
                if mean_latency is not None
                else ""
            )
        )

    if failures:
        print("\nFAILURES")

        for result in failures:
            print(
                f"- {result['question']} "
                f"-> {result['error_code']}: "
                f"{result['error_message']}"
            )

    print("\nFiles created:")
    print(f"  {OUTPUT_CSV}")
    print(f"  {OUTPUT_JSON}")


# ============================================================
# MAIN
# ============================================================

async def main():
    if not AUTH_TOKEN:
        raise RuntimeError(
            "\nEXTENSION_BOT_TOKEN is not set.\n\n"
            "Example:\n"
            "export EXTENSION_BOT_TOKEN='your-token-here'\n"
        )

    websocket_url = (
        f"{WS_URL}?token={AUTH_TOKEN}"
    )

    results = []

    print(
        f"Connecting to {WS_URL}"
    )

    async with websockets.connect(
        websocket_url,
        ping_interval=20,
        ping_timeout=20,
        max_size=10_000_000,
    ) as websocket:

        print("Connected successfully.")

        for index, prompt_info in enumerate(
            PROMPTS[:1],
            start=1
        ):
            for run_number in range(
                1,
                RUNS_PER_QUESTION + 1
            ):
                print(
                    f"\nTest "
                    f"{index}/{len(PROMPTS)}"
                )

                result = await test_question(
                    websocket,
                    prompt_info,
                    run_number
                )

                results.append(result)

                # Save continuously so a crash does not
                # lose completed benchmark results.
                save_json(results)
                save_csv(results)

                # Small pause so we aren't hammering
                # the model service.
                await asyncio.sleep(0.5)

    print_summary(results)


if __name__ == "__main__":
    asyncio.run(main())
