import base64
import json
import os
from datetime import datetime, timedelta

import frappe
import requests
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.padding import PKCS7
from frappe import _
from frappe.utils import get_datetime, get_site_path, now_datetime
from frappe.utils.password import set_encrypted_password

from csf_mu.csf_mu.doctype.ebs_setting.ebs_setting import get_company_mra_settings

MRA_DATETIME_FORMAT = "%Y%m%d %H:%M:%S"
TOKEN_REFRESH_BUFFER = timedelta(minutes=10)
DEFAULT_TIMEOUT = 60


def _resolve_file_path(file_url):
	if not file_url:
		return None
	if file_url.startswith("/private/files/"):
		filename = file_url.replace("/private/files/", "", 1)
		return get_site_path("private", "files", filename)
	if file_url.startswith("/files/"):
		filename = file_url.replace("/files/", "", 1)
		return get_site_path("public", "files", filename)
	if file_url.startswith("/"):
		return get_site_path(file_url.lstrip("/"))
	return file_url


def _load_public_key(cert_path):
	with open(cert_path, "rb") as f:
		data = f.read()
	try:
		cert = x509.load_pem_x509_certificate(data)
	except ValueError:
		cert = x509.load_der_x509_certificate(data)
	return cert.public_key()


def _load_private_key(key_path):
	with open(key_path, "rb") as f:
		data = f.read()
	return serialization.load_pem_private_key(data, password=None)


def _aes_ecb_encrypt(key, data):
	padder = PKCS7(128).padder()
	padded = padder.update(data) + padder.finalize()
	cipher = Cipher(algorithms.AES(key), modes.ECB())
	encryptor = cipher.encryptor()
	return encryptor.update(padded) + encryptor.finalize()


def _aes_ecb_decrypt(key, data):
	cipher = Cipher(algorithms.AES(key), modes.ECB())
	decryptor = cipher.decryptor()
	decrypted = decryptor.update(data) + decryptor.finalize()
	unpadder = PKCS7(128).unpadder()
	return unpadder.update(decrypted) + unpadder.finalize()


def _auth_headers(settings_detail):
	return {
		"username": settings_detail.username,
		"ebsMraId": settings_detail.ebs_mra_id,
		"areaCode": settings_detail.area_code,
		"Content-Type": "application/json",
	}


def _transmit_headers(settings_detail, token):
	headers = _auth_headers(settings_detail)
	headers["token"] = token
	return headers


def _format_mra_datetime(dt):
	return get_datetime(dt).strftime(MRA_DATETIME_FORMAT)


def _parse_mra_datetime(value):
	if not value:
		return None
	if isinstance(value, datetime):
		return value
	try:
		return get_datetime(value)
	except Exception:
		pass
	try:
		return datetime.strptime(str(value), MRA_DATETIME_FORMAT)
	except Exception:
		return None


def get_token_and_mra_key(company, settings_detail=None):
	settings_detail = settings_detail or get_company_mra_settings(company)

	if not settings_detail.public_key_certificate:
		frappe.throw(_("Public Key Certificate is required in EBS Setting for company {0}.").format(company))

	now = now_datetime()
	cached_token = settings_detail.token
	cached_key_b64 = settings_detail.get_password(
		"mra_encryption_key", raise_exception=False
	)
	expiry_dt = _parse_mra_datetime(settings_detail.token_expiry)
	if cached_token and cached_key_b64 and expiry_dt:
		if expiry_dt - TOKEN_REFRESH_BUFFER > now:
			try:
				return cached_token, base64.b64decode(cached_key_b64)
			except Exception:
				pass

	cert_path = _resolve_file_path(settings_detail.public_key_certificate)
	if not cert_path or not os.path.exists(cert_path):
		frappe.throw("Public Key Certificate file not found.")

	public_key = _load_public_key(cert_path)
	aes_key = os.urandom(32)
	encrypt_key_b64 = base64.b64encode(aes_key).decode()

	password = settings_detail.get_password("password") or ""
	payload = {
		"username": settings_detail.username,
		"password": password,
		"encryptKey": encrypt_key_b64,
		"refreshToken": "true",
	}

	encrypted_payload = public_key.encrypt(
		json.dumps(payload).encode(),
		padding.PKCS1v15(),
	)
	auth_request = {
		"requestId": now.strftime("%Y%m%d%H%M%S"),
		"payload": base64.b64encode(encrypted_payload).decode(),
	}

	resp = requests.post(
		settings_detail.auth_url,
		headers=_auth_headers(settings_detail),
		json=auth_request,
		timeout=DEFAULT_TIMEOUT,
	)
	if resp.status_code >= 500:
		# MRA outage: raise HTTPError so the sender keeps the invoice PENDING and retries.
		resp.raise_for_status()
	if resp.status_code >= 400:
		raise frappe.ValidationError(
			f"Auth failed ({resp.status_code}): {resp.text}"
		)
	data = resp.json()

	if data.get("status") != "SUCCESS":
		frappe.throw(str(data))

	settings_detail.db_set("token", data.get("token"), update_modified=False)
	expiry_dt = _parse_mra_datetime(data.get("expiryDate"))
	if expiry_dt:
		settings_detail.db_set("token_expiry", expiry_dt, update_modified=False)
	else:
		settings_detail.db_set(
			"token_expiry", data.get("expiryDate"), update_modified=False
		)

	encrypted_key_b64 = data.get("key") or ""
	if not encrypted_key_b64:
		raise frappe.ValidationError(f"Auth response missing key: {data}")

	decrypted = _aes_ecb_decrypt(aes_key, base64.b64decode(encrypted_key_b64))
	try:
		mra_key = base64.b64decode(decrypted)
	except Exception:
		mra_key = decrypted
	set_encrypted_password(
		"EBS Setting", settings_detail.name, base64.b64encode(mra_key).decode(), "mra_encryption_key"
	)

	return data.get("token"), mra_key


def sign_payload(payload_json, settings_detail):
	if not settings_detail.enable_invoice_signature:
		return ""
	if not settings_detail.private_key_file:
		frappe.throw("Private Key File is required when invoice signature is enabled.")

	key_path = _resolve_file_path(settings_detail.private_key_file)
	if not key_path or not os.path.exists(key_path):
		frappe.throw("Private Key File not found.")

	private_key = _load_private_key(key_path)
	signature = private_key.sign(
		payload_json.encode(),
		padding.PKCS1v15(),
		hashes.SHA256(),
	)
	return base64.b64encode(signature).decode()


def encrypt_invoice(payload_json, mra_key):
	if not mra_key:
		frappe.throw("MRA encryption key is missing.")
	encrypted = _aes_ecb_encrypt(mra_key, payload_json.encode())
	return base64.b64encode(encrypted).decode()


def transmit_invoice(payload_json, signed_hash, company, settings_detail=None):
	settings_detail = settings_detail or get_company_mra_settings(company)
	token, mra_key = get_token_and_mra_key(company=company, settings_detail=settings_detail)

	request_id = now_datetime().strftime("%Y%m%d%H%M%S")
	request_datetime = _format_mra_datetime(now_datetime())

	encrypted_invoice = encrypt_invoice(payload_json, mra_key)

	request_payload = {
		"requestId": request_id,
		"requestDateTime": request_datetime,
		"signedHash": signed_hash or "",
		"encryptedInvoice": encrypted_invoice,
	}

	resp = requests.post(
		settings_detail.transmit_url,
		headers=_transmit_headers(settings_detail, token),
		json=request_payload,
		timeout=DEFAULT_TIMEOUT,
	)
	if resp.status_code >= 500:
		# MRA outage: raise HTTPError so the sender keeps the invoice PENDING and retries.
		resp.raise_for_status()
	if resp.status_code >= 400:
		raise frappe.ValidationError(
			f"Transmit failed ({resp.status_code}): {resp.text}"
		)
	return request_payload, resp.json()
