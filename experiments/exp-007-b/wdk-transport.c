// SPDX-License-Identifier: GPL-3.0-only
// Compile-only KMDF component. This translation unit cannot dispatch an IRP.
#include <ntddk.h>
#include <wdf.h>
#include <bthdef.h>
#include <bthioctl.h>
#include <bthddi.h>
#include "trial.h"

static const GUID AapService = {
    0x74ec2172, 0x0bad, 0x4d01, {0x8f, 0x77, 0x99, 0x7b, 0x2b, 0xe0, 0x72, 0x2a}
};

// Inputs must come from successful GET_ENUMINFO and GET_DEVINFO requests on
// the same service child's lower target in the current D0 lifetime.
NTSTATUS GatePrepareOpen(WDFDEVICE child, const BTH_ENUMERATOR_INFO *service, size_t serviceBytes,
                         const BTH_DEVICE_INFO *device, size_t deviceBytes,
                         PFNBTHPORT_INDICATION_CALLBACK callback, void *generationContext,
                         struct _BRB_L2CA_OPEN_CHANNEL *brb)
{
    if (!child || !service || !device || !brb || !callback || !generationContext ||
        serviceBytes < sizeof *service || deviceBytes < sizeof *device ||
        brb->Hdr.Type != BRB_L2CA_OPEN_CHANNEL)
        return STATUS_INVALID_PARAMETER;

    if (!IsEqualGUID(&service->Guid, &AapService) || service->VidType != 1 ||
        service->Vid != 0x004c || service->Pid != 0x2030 ||
        (device->flags & (BDIF_ADDRESS | BDIF_PAIRED)) != (BDIF_ADDRESS | BDIF_PAIRED) ||
        !device->address || (device->address >> 48) != 0)
        return STATUS_DEVICE_CONFIGURATION_ERROR;

    // Fresh BRB initialized by BthPort. The enum Port is undefined for some
    // enumerations. A1 independently measured this exact peer class and PSM.
    brb->BtAddress = device->address;
    brb->Psm = 0x1001;
    brb->ChannelFlags = CF_LINK_AUTHENTICATED | CF_LINK_ENCRYPTED | CF_LINK_SUPPRESS_PIN;
    brb->IncomingQueueDepth = 1;
    brb->CallbackFlags = CALLBACK_DISCONNECT;
    brb->Callback = callback;
    brb->CallbackContext = generationContext;
    brb->ReferenceObject = WdfDeviceWdmGetDeviceObject(child);
    return STATUS_SUCCESS;
}

// Called only for a delivered lower completion. Preserve the refusal only
// when the union contains a peer response instead of the original PSM.
Completion GateOpenEvidence(NTSTATUS ioStatus, const struct _BRB_L2CA_OPEN_CHANNEL *brb)
{
    Completion result = { .completed = true, .io_status = ioStatus };
    // Supply NULL when the lower request failed before BthPort produced BRB results.
    if (!brb)
        return result;
    result.brb_valid = result.bt_valid = true;
    result.brb_status = brb->Hdr.Status;
    result.bt_status = brb->Hdr.BtStatus;
    if (brb->Hdr.Status == STATUS_REQUEST_NOT_ACCEPTED) {
        result.refusal_valid = true;
        result.refusal = brb->Response;
    }
    if (ioStatus == STATUS_SUCCESS && brb->Hdr.Status == STATUS_SUCCESS &&
        brb->Hdr.BtStatus == BTH_ERROR_SUCCESS && brb->ChannelHandle) {
        if (brb->InResults.Params.Flags & CFG_MTU)
            result.mtu_in = brb->InResults.Params.Mtu;
        if (brb->OutResults.Params.Flags & CFG_MTU)
            result.mtu_out = brb->OutResults.Params.Mtu;
    }
    return result;
}

// Both inputs are retained kernel-side from the same open generation.
NTSTATUS GatePrepareClose(BTH_ADDR peer, L2CAP_CHANNEL_HANDLE channel,
                          struct _BRB_L2CA_CLOSE_CHANNEL *brb)
{
    if (!peer || !channel || !brb || brb->Hdr.Type != BRB_L2CA_CLOSE_CHANNEL)
        return STATUS_INVALID_PARAMETER;
    brb->BtAddress = peer;
    brb->ChannelHandle = channel;
    return STATUS_SUCCESS;
}
