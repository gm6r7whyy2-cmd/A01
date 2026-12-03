"""Resolve an owner's ONVIF device address to its advertised RTSP stream."""
import base64
import hashlib
import os
from datetime import datetime, timezone
from urllib.parse import quote, urlsplit, urlunsplit
from xml.etree import ElementTree as ET

import httpx


SOAP = 'http://www.w3.org/2003/05/soap-envelope'
DEVICE = 'http://www.onvif.org/ver10/device/wsdl'
MEDIA = 'http://www.onvif.org/ver10/media/wsdl'
SCHEMA = 'http://www.onvif.org/ver10/schema'
SECURITY = 'http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-secext-1.0.xsd'
UTILITY = 'http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd'
TOKEN = 'http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-profile-1.0'


def node(parent, namespace, name, value=None):
    child = ET.SubElement(parent, f'{{{namespace}}}{name}')
    child.text = value
    return child


def request(client, url, namespace, operation, username, password, fill=None):
    envelope = ET.Element(f'{{{SOAP}}}Envelope')
    if username:
        header = node(envelope, SOAP, 'Header')
        credentials = node(node(header, SECURITY, 'Security'), SECURITY, 'UsernameToken')
        created = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        nonce = os.urandom(20)
        digest = hashlib.sha1(nonce + created.encode() + password.encode()).digest()
        node(credentials, SECURITY, 'Username', username)
        node(credentials, SECURITY, 'Password', base64.b64encode(digest).decode()).set('Type', TOKEN + '#PasswordDigest')
        node(credentials, SECURITY, 'Nonce', base64.b64encode(nonce).decode()).set(
            'EncodingType', 'http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary')
        node(credentials, UTILITY, 'Created', created)
    body = node(node(envelope, SOAP, 'Body'), namespace, operation)
    if fill:
        fill(body)
    with client.stream('POST', url, content=ET.tostring(envelope, encoding='utf-8'),
                       headers={'Content-Type': f'application/soap+xml; charset=utf-8; action="{namespace}/{operation}"'}) as response:
        response.raise_for_status()
        payload = bytearray()
        for chunk in response.iter_bytes(chunk_size=8192):
            payload.extend(chunk)
            if len(payload) > 512 * 1024:
                raise ValueError('ONVIF javobi juda katta.')
    result = ET.fromstring(payload)
    if result.find(f'.//{{{SOAP}}}Fault') is not None:
        raise ValueError('ONVIF kamera so‘rovni qabul qilmadi.')
    return result


def resolve(device_url, username, password):
    device = urlsplit(device_url)
    auth = httpx.DigestAuth(username, password) if username else None
    try:
        with httpx.Client(auth=auth, timeout=4, trust_env=False) as client:
            capabilities = request(client, device_url, DEVICE, 'GetCapabilities', username, password,
                                   lambda body: node(body, DEVICE, 'Category', 'Media'))
            address = capabilities.findtext('.//{*}Media/{*}XAddr', '').strip()
            media = urlsplit(address)
            if media.scheme not in ('http', 'https') or not media.hostname or not media.path:
                raise ValueError('ONVIF Media xizmati topilmadi.')
            # Some cameras advertise their old IP. Keep the owner's host and use the advertised service path.
            host = f'[{device.hostname}]' if ':' in device.hostname else device.hostname
            port = media.port or device.port
            media_url = urlunsplit((device.scheme, host + (f':{port}' if port else ''), media.path, media.query, ''))
            profiles = request(client, media_url, MEDIA, 'GetProfiles', username, password)
            profile = next(p for p in profiles.findall('.//{*}Profiles')
                           if p.get('token') and p.find('{*}VideoEncoderConfiguration') is not None)

            def fill(body):
                setup = node(body, MEDIA, 'StreamSetup')
                node(setup, SCHEMA, 'Stream', 'RTP-Unicast')
                node(node(setup, SCHEMA, 'Transport'), SCHEMA, 'Protocol', 'RTSP')
                node(body, MEDIA, 'ProfileToken', profile.get('token'))

            response = request(client, media_url, MEDIA, 'GetStreamUri', username, password, fill)
            stream = urlsplit(response.findtext('.//{*}MediaUri/{*}Uri', '').strip())
            if stream.scheme != 'rtsp' or not stream.hostname:
                raise ValueError('ONVIF kamera RTSP manzilini bermadi.')
            authority = host + (f':{stream.port}' if stream.port else '')
            if username:
                authority = f'{quote(username, safe="")}:{quote(password, safe="")}@{authority}'
            return urlunsplit((stream.scheme, authority, stream.path, stream.query, ''))
    except (httpx.HTTPError, ET.ParseError, StopIteration, ValueError):
        raise ValueError('ONVIF orqali oqim topilmadi. IP, port, ONVIF sozlamasi va loginni tekshiring.') from None
