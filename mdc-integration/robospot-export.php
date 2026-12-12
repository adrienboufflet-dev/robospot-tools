<?php
/**
 * robospot-export.php - RoboSpot BaseStation config generator for COURS MDC.
 *
 * Receives a multipart POST:
 *   - template : the original BaseStation config backup (binary, e.g. work.bin)
 *   - payload  : JSON string:
 *       {
 *         "output": "robospot-upload.bin",
 *         "shows": [
 *           { "block": 0, "name": "MOB 7 JUL",
 *             "fixtures": [ { "slot": 0, "ip": "10.126.218.28" } ] }
 *         ]
 *       }
 *
 * Responds with the patched .bin as a file download.
 *
 * Binary layout (reverse-engineered, see robospot-tools README):
 *   file   := block * N + tail          block = 43422 bytes
 *   name   : block+0x7BE0, 32 bytes null-padded ASCII
 *   table  : block+0x802C, 10 x 16 bytes null-padded ASCII (slot 0 = current)
 *   fixture: block+4+128*slot; IP at +0x36 (16 bytes null-padded)
 *
 * Only names and IPs are patched; every other byte of the template is
 * preserved byte-for-byte.
 */
require_once($_SERVER['DOCUMENT_ROOT'] . "/Blocks/Blocks-V2/includes/auth.php");
if (!auth_current_user()) { http_response_code(403); exit("Not authenticated"); }

const STRIDE        = 43422;
const FIX_BASE      = 4;
const FIX_STRIDE    = 128;
const FIX_COUNT     = 20;
const IP_OFF        = 0x36;
const IP_LEN        = 16;
const NAME_CUR_OFF  = 0x7BE0;
const NAME_CUR_LEN  = 32;
const NAME_TBL_OFF  = 0x802C;
const NAME_TBL_LEN  = 16;
const NAME_TBL_COUNT = 10;

function rs_fail(string $msg): void {
    http_response_code(400);
    header("Content-Type: text/plain; charset=utf-8");
    exit("RoboSpot export error: $msg\n");
}

function rs_write_field(string &$data, int $off, int $len, string $text): void {
    $raw = preg_replace('/[^\x20-\x7E]/', '', $text) ?? "";
    if (strlen($raw) >= $len) {
        rs_fail("name '$text' too long (max " . ($len - 1) . " ASCII chars)");
    }
    $data = substr($data, 0, $off) . $raw . str_repeat("\0", $len - strlen($raw))
          . substr($data, $off + $len);
}

function rs_validate_ip(string $ip): bool {
    return (bool)filter_var($ip, FILTER_VALIDATE_IP, FILTER_FLAG_IPV4);
}

if ($_SERVER["REQUEST_METHOD"] !== "POST") {
    rs_fail("POST a multipart form with 'template' file and 'payload' JSON.");
}
if (!isset($_FILES["template"]) || $_FILES["template"]["error"] !== UPLOAD_ERR_OK) {
    rs_fail("missing or invalid template upload");
}
$payload = json_decode($_POST["payload"] ?? "", true);
if (!is_array($payload) || !isset($payload["shows"])) {
    rs_fail("invalid payload JSON");
}

$data = file_get_contents($_FILES["template"]["tmp_name"]);
if ($data === false) rs_fail("could not read template");

$nblocks = intdiv(strlen($data), STRIDE);
$extra   = strlen($data) % STRIDE;
if ($extra > 1) {
    rs_fail("template size " . strlen($data) . " is not a RoboSpot config (not a multiple of " . STRIDE . ")");
}

foreach ($payload["shows"] as $show) {
    $block = (int)($show["block"] ?? -1);
    if ($block < 0 || $block >= $nblocks) rs_fail("block $block out of range (0.." . ($nblocks - 1) . ")");
    $base = $block * STRIDE;

    if (!empty($show["name"])) {
        rs_write_field($data, $base + NAME_CUR_OFF, NAME_CUR_LEN, (string)$show["name"]);
        rs_write_field($data, $base + NAME_TBL_OFF, NAME_TBL_LEN, (string)$show["name"]);
    }

    foreach (($show["fixtures"] ?? []) as $fx) {
        $slot = (int)($fx["slot"] ?? -1);
        $ip   = (string)($fx["ip"] ?? "");
        if ($slot < 0 || $slot >= FIX_COUNT) rs_fail("fixture slot $slot out of range (0.." . (FIX_COUNT - 1) . ")");
        if ($ip !== "" && !rs_validate_ip($ip)) rs_fail("invalid IPv4 address: '$ip'");
        if ($ip !== "") {
            $off = $base + FIX_BASE + $slot * FIX_STRIDE + IP_OFF;
            rs_write_field($data, $off, IP_LEN, $ip);
        }
    }
}

$outName = preg_replace('/[^A-Za-z0-9._-]/', '', $payload["output"] ?? "") ?: "robospot-upload.bin";
header("Content-Type: application/octet-stream");
header("Content-Disposition: attachment; filename=\"$outName\"");
header("Content-Length: " . strlen($data));
echo $data;
