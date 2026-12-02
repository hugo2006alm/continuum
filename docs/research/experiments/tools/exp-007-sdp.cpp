// SPDX-License-Identifier: GPL-3.0-only
// Disposable Windows x64 inventory and SDP probe. No raw records are written.
#include <winsock2.h>
#include <windows.h>
#include <ws2bth.h>
#include <bluetoothapis.h>
#include <bthioctl.h>

#include <array>
#include <cstdio>
#include <cwchar>
#include <string_view>

static_assert(sizeof(BTH_LOCAL_RADIO_INFO) == 292);

void print_guid(const GUID& id) {
    std::printf("%08lx-%04x-%04x-%02x%02x-", id.Data1, id.Data2, id.Data3,
                id.Data4[0], id.Data4[1]);
    for (int i = 2; i < 8; ++i) std::printf("%02x", id.Data4[i]);
}

bool radio_inventory(HANDLE radio) {
    BTH_LOCAL_RADIO_INFO info{};
    DWORD count = 0;
    if (!DeviceIoControl(radio, IOCTL_BTH_GET_LOCAL_INFO, nullptr, 0,
                         &info, sizeof(info), &count, nullptr)) {
        std::printf("local_radio_win32_error=%lu\n", GetLastError());
        return false;
    }
    if (count != sizeof(info)) {
        std::printf("local_radio_unexpected_bytes=%lu\n", count);
        return false;
    }
    const auto& lmp = info.radioInfo;
    std::printf("local_radio_bytes=%lu hci=%u hci_revision=0x%04x lmp=%u "
                "lmp_subversion=0x%04x manufacturer=%u lmp_features=0x%016llx\n",
                count, info.hciVersion, info.hciRevision, lmp.lmpVersion,
                lmp.lmpSubversion, lmp.mfg, lmp.lmpSupportedFeatures);

    BTH_HOST_FEATURE_MASK host{};
    if (!DeviceIoControl(radio, IOCTL_BTH_GET_HOST_SUPPORTED_FEATURES, nullptr, 0,
                         &host, sizeof(host), &count, nullptr)) {
        std::printf("host_features_win32_error=%lu\n", GetLastError());
    } else if (count != sizeof(host)) {
        std::printf("host_features_unexpected_bytes=%lu\n", count);
    } else {
        std::printf("host_features_bytes=%lu mask=0x%016llx\n", count, host.Mask);
    }
    return true;
}

bool find_airpods(HANDLE radio, BLUETOOTH_DEVICE_INFO& airpods) {
    BLUETOOTH_DEVICE_SEARCH_PARAMS search{};
    search.dwSize = sizeof(search);
    search.hRadio = radio;
    search.fReturnAuthenticated = TRUE;
    search.fReturnRemembered = TRUE;
    search.fReturnConnected = TRUE;
    BLUETOOTH_DEVICE_INFO peer{};
    peer.dwSize = sizeof(peer);
    HANDLE enumeration = BluetoothFindFirstDevice(&search, &peer);
    if (!enumeration) {
        std::printf("peer_enum_win32_error=%lu\n", GetLastError());
        return false;
    }
    unsigned matches = 0;
    do {
        if (peer.fAuthenticated && std::wcsstr(peer.szName, L"AirPods")) {
            airpods = peer;
            ++matches;
        }
    } while (BluetoothFindNextDevice(enumeration, &peer));
    const DWORD error = GetLastError();
    BluetoothFindDeviceClose(enumeration);
    if (error != ERROR_NO_MORE_ITEMS || matches != 1) {
        std::printf("peer_enum_end=%lu authenticated_name_matches=%u\n", error, matches);
        return false;
    }
    std::printf("peer_authenticated=%u remembered=%u connected=%u\n",
                airpods.fAuthenticated != FALSE, airpods.fRemembered != FALSE,
                airpods.fConnected != FALSE);
    return true;
}

void installed_services(HANDLE radio, BLUETOOTH_DEVICE_INFO& peer) {
    std::array<GUID, 64> services{};
    DWORD count = static_cast<DWORD>(services.size());
    const DWORD rc = BluetoothEnumerateInstalledServices(radio, &peer, &count, services.data());
    std::printf("installed_services_win32=%lu count=%lu\n", rc, count);
    if (rc != ERROR_SUCCESS || count > services.size()) return;
    for (DWORD i = 0; i < count; ++i) {
        std::printf("installed_uuid=");
        print_guid(services[i]);
        std::puts("");
    }
}

// Print UUIDs and small numeric protocol parameters only. Omit strings, addresses,
// record handles and unrelated attributes, including anything returned unexpectedly.
void print_element(const SDP_ELEMENT_DATA& item, unsigned depth) {
    if (depth > 6) {
        std::printf("<depth-limit>");
        return;
    }
    if (item.type == SDP_TYPE_SEQUENCE || item.type == SDP_TYPE_ALTERNATIVE) {
        const bool sequence = item.type == SDP_TYPE_SEQUENCE;
        BYTE* value = sequence ? item.data.sequence.value : item.data.alternative.value;
        const ULONG length = sequence ? item.data.sequence.length : item.data.alternative.length;
        HBLUETOOTH_CONTAINER_ELEMENT cursor = nullptr;
        std::printf("[");
        for (unsigned index = 0; index < 64; ++index) {
            SDP_ELEMENT_DATA child{};
            const DWORD rc = BluetoothSdpGetContainerElementData(
                value, length, &cursor, &child);
            if (rc == ERROR_NO_MORE_ITEMS) break;
            if (index) std::printf(" ");
            if (rc != ERROR_SUCCESS) {
                std::printf("<parse-win32=%lu>", rc);
                break;
            }
            print_element(child, depth + 1);
            if (index == 63) std::printf(" <element-limit>");
        }
        std::printf("]");
        return;
    }
    switch (item.specificType) {
    case SDP_ST_UUID16: std::printf("uuid16:0x%04x", item.data.uuid16); break;
    case SDP_ST_UUID32: std::printf("uuid32:0x%08lx", item.data.uuid32); break;
    case SDP_ST_UUID128: std::printf("uuid128:"); print_guid(item.data.uuid128); break;
    case SDP_ST_UINT8: std::printf("u8:0x%02x", item.data.uint8); break;
    case SDP_ST_UINT16: std::printf("u16:0x%04x", item.data.uint16); break;
    default: std::printf("<element-type=%u>", static_cast<unsigned>(item.type)); break;
    }
}

void print_record(ULONG index, BLOB& blob) {
    std::printf("record=%lu bytes=%lu\n", index, blob.cbSize);
    for (USHORT id : std::array<USHORT, 3>{0x0001, 0x0004, 0x000d}) {
        SDP_ELEMENT_DATA item{};
        const DWORD rc = BluetoothSdpGetAttributeValue(blob.pBlobData, blob.cbSize, id, &item);
        if (rc != ERROR_SUCCESS) {
            std::printf("  attr=0x%04x win32=%lu\n", id, rc);
            continue;
        }
        std::printf("  attr=0x%04x ", id);
        print_element(item, 0);
        std::puts("");
    }
}

void query_sdp(const BLUETOOTH_DEVICE_INFO& peer, bool fresh, USHORT uuid) {
    WSADATA data{};
    const int startup = WSAStartup(MAKEWORD(2, 2), &data);
    if (startup) {
        std::printf("wsa_startup_error=%d\n", startup);
        return;
    }

    SOCKADDR_BTH address{};
    address.addressFamily = AF_BTH;
    address.btAddr = peer.Address.ullLong;
    wchar_t context[128]{};
    DWORD context_size = static_cast<DWORD>(std::size(context));
    if (WSAAddressToStringW(reinterpret_cast<SOCKADDR*>(&address), sizeof(address),
                            nullptr, context, &context_size) == SOCKET_ERROR) {
        std::printf("wsa_address_error=%d\n", WSAGetLastError());
        WSACleanup();
        return;
    }
    BTH_QUERY_SERVICE query{};
    query.type = SDP_SERVICE_SEARCH_ATTRIBUTE_REQUEST;
    query.uuids[0].uuidType = SDP_ST_UUID16;
    query.uuids[0].u.uuid16 = uuid;
    // One sorted range obtains descriptor attributes. Only the three allowlisted
    // attribute trees are printed; other values are never written to disk.
    query.numRange = 1;
    query.pRange[0].minAttribute = 0x0001;
    query.pRange[0].maxAttribute = 0x000d;
    BLOB restrictions{sizeof(query), reinterpret_cast<BYTE*>(&query)};
    WSAQUERYSETW request{};
    request.dwSize = sizeof(request);
    request.dwNameSpace = NS_BTH;
    request.lpszContext = context;
    request.lpBlob = &restrictions;

    std::printf("sdp_mode=%s search_uuid=0x%04x\n", fresh ? "fresh" : "cached", uuid);
    std::fflush(stdout);
    HANDLE lookup = nullptr;
    if (WSALookupServiceBeginW(&request, fresh ? LUP_FLUSHCACHE : 0, &lookup) == SOCKET_ERROR) {
        std::printf("sdp_begin_wsa_error=%d\n", WSAGetLastError());
        WSACleanup();
        return;
    }
    alignas(WSAQUERYSETW) std::array<BYTE, 65536> output{};
    ULONG count = 0;
    while (count < 64) {
        auto* result = reinterpret_cast<WSAQUERYSETW*>(output.data());
        *result = {};
        result->dwSize = sizeof(*result);
        DWORD bytes = static_cast<DWORD>(output.size());
        if (WSALookupServiceNextW(lookup, LUP_RETURN_BLOB, &bytes, result) == SOCKET_ERROR) {
            std::printf("sdp_end_wsa=%d records=%lu\n", WSAGetLastError(), count);
            break;
        }
        ++count;
        if (result->lpBlob && result->lpBlob->pBlobData) print_record(count, *result->lpBlob);
        else std::printf("record=%lu blob_absent\n", count);
    }
    if (count == 64) std::puts("sdp_record_limit=64");
    WSALookupServiceEnd(lookup);
    WSACleanup();
}

int main(int argc, char** argv) {
    const std::string_view mode = argc == 2 ? argv[1] : "";
    if (mode != "local" && mode != "cached" && mode != "fresh") {
        std::fputs("Usage: exp007 local|cached|fresh (fresh sends standard SDP queries)\n", stderr);
        return 2;
    }
    BLUETOOTH_FIND_RADIO_PARAMS search{sizeof(search)};
    HANDLE radio = nullptr;
    HANDLE enumeration = BluetoothFindFirstRadio(&search, &radio);
    if (!enumeration) {
        std::printf("radio_enum_win32_error=%lu\n", GetLastError());
        return 1;
    }
    HANDLE other = nullptr;
    const bool multiple = BluetoothFindNextRadio(enumeration, &other) != FALSE;
    BluetoothFindRadioClose(enumeration);
    if (multiple) {
        CloseHandle(other);
        CloseHandle(radio);
        std::puts("multiple_radios_refusing_to_choose");
        return 1;
    }

    BLUETOOTH_DEVICE_INFO peer{};
    const bool inventory_ok = radio_inventory(radio);
    const bool peer_ok = find_airpods(radio, peer);
    if (peer_ok) installed_services(radio, peer);
    CloseHandle(radio);
    if (peer_ok && mode != "local") {
        // Public Browse Root, audio sink (positive control), and L2CAP protocol.
        for (USHORT uuid : std::array<USHORT, 3>{0x1002, 0x110b, 0x0100}) query_sdp(peer, mode == "fresh", uuid);
    }
    return inventory_ok && peer_ok ? 0 : 1;
}
