#!/usr/bin/env python3
"""Open Quick Settings on a Sony Bravia TV over the network.

  bravia.py codes               list the remote codes the TV reports
  bravia.py send [NAME|CODE]    send one code to the TV
  bravia.py build [NAME|CODE]   build an Apple Shortcut that sends it (macOS)

NAME|CODE defaults to ActionMenu, which opens Quick Settings on an A8H.
Settings come from .env (see .env.example) or the environment.
"""
import json
import os
import plistlib
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SHORTCUT_NAME = "TV Quick Settings"
ACTION_MENU = "AAAAAgAAAMQAAABLAw=="
SOAP = (
    '<?xml version="1.0"?>'
    '<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
    's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body>'
    '<u:X_SendIRCC xmlns:u="urn:schemas-sony-com:service:IRCC:1">'
    "<IRCCCode>{code}</IRCCCode></u:X_SendIRCC></s:Body></s:Envelope>"
)


def load_config():
    values = {}
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip().strip("\"'")
    config = []
    for key in ("BRAVIA_HOST", "BRAVIA_PSK"):
        value = os.environ.get(key) or values.get(key)
        if not value:
            sys.exit(f"{key} is not set. Copy .env.example to .env and fill it in.")
        config.append(value)
    return config


def ircc_headers(psk):
    return {
        "Content-Type": "text/xml; charset=UTF-8",
        "SOAPACTION": '"urn:schemas-sony-com:service:IRCC:1#X_SendIRCC"',
        "X-Auth-PSK": psk,
    }


def post(url, headers, body):
    request = urllib.request.Request(url, data=body.encode(), headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.read().decode()
    except urllib.error.HTTPError as error:
        hint = " Check BRAVIA_PSK." if error.code in (401, 403) else ""
        sys.exit(f"The TV answered HTTP {error.code}.{hint}")
    except OSError as error:
        sys.exit(f"Could not reach the TV at {url}: {error}")


def get_codes(host, psk):
    body = {"method": "getRemoteControllerInfo", "id": 1, "params": [], "version": "1.0"}
    headers = {"Content-Type": "application/json", "X-Auth-PSK": psk}
    reply = json.loads(post(f"http://{host}/sony/system", headers, json.dumps(body)))
    if "result" not in reply:
        sys.exit(f"The TV returned an error: {reply.get('error')}")
    return {item["name"]: item["value"] for item in reply["result"][1]}


def resolve(host, psk, wanted):
    """Turn a code name into its value. Raw codes pass straight through."""
    if wanted.lower() == "actionmenu":
        return ACTION_MENU
    if wanted.startswith("AAAA"):
        return wanted
    for name, value in get_codes(host, psk).items():
        if name.lower() == wanted.lower():
            return value
    sys.exit(f"The TV has no code named {wanted}. Run 'bravia.py codes' to list them.")


def text_token(text):
    return {
        "Value": {"string": text, "attachmentsByRange": {}},
        "WFSerializationType": "WFTextTokenString",
    }


def build(host, psk, code):
    if sys.platform != "darwin":
        sys.exit("Building the shortcut needs a Mac, because macOS has to sign it.")
    text_id = str(uuid.uuid4()).upper()
    headers = [
        {"WFItemType": 0, "WFKey": text_token(key), "WFValue": text_token(value)}
        for key, value in ircc_headers(psk).items()
    ]
    workflow = {
        "WFWorkflowClientVersion": "2302.0.4",
        "WFWorkflowMinimumClientVersion": 900,
        "WFWorkflowMinimumClientVersionString": "900",
        "WFWorkflowHasShortcutInputVariables": False,
        "WFWorkflowIcon": {
            "WFWorkflowIconStartColor": 463140863,
            "WFWorkflowIconGlyphNumber": 59511,
        },
        "WFWorkflowImportQuestions": [],
        "WFWorkflowInputContentItemClasses": [],
        "WFWorkflowOutputContentItemClasses": [],
        "WFWorkflowTypes": [],
        "WFWorkflowActions": [
            {
                "WFWorkflowActionIdentifier": "is.workflow.actions.gettext",
                "WFWorkflowActionParameters": {
                    "UUID": text_id,
                    "WFTextActionText": SOAP.format(code=code),
                },
            },
            {
                "WFWorkflowActionIdentifier": "is.workflow.actions.downloadurl",
                "WFWorkflowActionParameters": {
                    "UUID": str(uuid.uuid4()).upper(),
                    "WFURL": f"http://{host}/sony/IRCC",
                    "WFHTTPMethod": "POST",
                    "ShowHeaders": True,
                    "WFHTTPHeaders": {
                        "Value": {"WFDictionaryFieldValueItems": headers},
                        "WFSerializationType": "WFDictionaryFieldValue",
                    },
                    "WFHTTPBodyType": "File",
                    "WFRequestVariable": {
                        "Value": {
                            "OutputUUID": text_id,
                            "Type": "ActionOutput",
                            "OutputName": "Text",
                        },
                        "WFSerializationType": "WFTextTokenAttachment",
                    },
                },
            },
        ],
    }
    output = ROOT / "build" / f"{SHORTCUT_NAME}.shortcut"
    output.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        unsigned = Path(folder) / output.name
        unsigned.write_bytes(plistlib.dumps(workflow, fmt=plistlib.FMT_BINARY))
        result = subprocess.run(
            ["shortcuts", "sign", "--mode", "people-who-know-me",
             "--input", str(unsigned), "--output", str(output)]
        )
    if result.returncode != 0 or not output.exists():
        sys.exit("macOS could not sign the shortcut. Check that you are signed in to iCloud.")
    print(f"Built {output}")


def main():
    args = sys.argv[1:]
    if not args or len(args) > 2 or args[0] not in ("codes", "send", "build"):
        sys.exit(__doc__.strip())
    host, psk = load_config()
    if args[0] == "codes":
        for name, value in get_codes(host, psk).items():
            print(f"{name:32} {value}")
        return
    code = resolve(host, psk, args[1] if len(args) == 2 else "ActionMenu")
    if args[0] == "send":
        post(f"http://{host}/sony/IRCC", ircc_headers(psk), SOAP.format(code=code))
        print("Sent")
    else:
        build(host, psk, code)


if __name__ == "__main__":
    main()
