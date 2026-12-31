// SPDX-License-Identifier: GPL-3.0-only
using System.Runtime.InteropServices;

namespace Continuum.Tray;

// Core Audio EDataFlow and ERole values. No streams are opened.
internal enum EndpointFlow { Render = 0, Capture = 1 }
internal enum EndpointRole { Multimedia = 1, Communications = 2 }

/// <summary>Reads the requested Windows endpoint default, not actual playback or AirPods ownership.</summary>
internal static class CoreAudioEndpoint
{
    private const uint ReadOnlyStore = 0;
    private const ushort WideStringVariant = 31;

    internal static string? ReadDefaultName(EndpointFlow flow, EndpointRole role)
    {
        object? enumeratorObject = null;
        IMMDevice? device = null;
        IPropertyStore? store = null;
        var result = default(PropVariant);
        try
        {
            enumeratorObject = new MMDeviceEnumerator();
            var enumerator = (IMMDeviceEnumerator)enumeratorObject;
            if (enumerator.GetDefaultAudioEndpoint((int)flow, (int)role, out device) < 0 || device is null)
                return null;
            if (device.OpenPropertyStore(ReadOnlyStore, out store) < 0 || store is null)
                return null;
            var friendlyName = new PropertyKey(new Guid("A45C254E-DF1C-4EFD-8020-67D146A850E0"), 14);
            if (store.GetValue(ref friendlyName, out result) < 0 || result.Type != WideStringVariant || result.Pointer == 0)
                return null;
            return Marshal.PtrToStringUni(result.Pointer);
        }
        catch (Exception exception) when (exception is COMException or InvalidCastException)
        {
            return null;
        }
        finally
        {
            _ = PropVariantClear(ref result);
            Release(store);
            Release(device);
            Release(enumeratorObject);
        }
    }

    private static void Release(object? value)
    {
        if (value is not null && Marshal.IsComObject(value))
            _ = Marshal.ReleaseComObject(value);
    }

    [DllImport("ole32.dll", ExactSpelling = true)]
    private static extern int PropVariantClear(ref PropVariant value);

    [ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
    private class MMDeviceEnumerator { }

    [ComImport, Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IMMDeviceEnumerator
    {
        [PreserveSig] int EnumAudioEndpoints(int flow, uint stateMask, out nint devices);
        [PreserveSig] int GetDefaultAudioEndpoint(int flow, int role, [MarshalAs(UnmanagedType.Interface)] out IMMDevice? device);
    }

    [ComImport, Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IMMDevice
    {
        [PreserveSig] int Activate(ref Guid iid, uint clsCtx, nint activationParams, out nint instance);
        [PreserveSig] int OpenPropertyStore(uint access, [MarshalAs(UnmanagedType.Interface)] out IPropertyStore? properties);
    }

    [ComImport, Guid("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IPropertyStore
    {
        [PreserveSig] int GetCount(out uint count);
        [PreserveSig] int GetAt(uint index, out PropertyKey key);
        [PreserveSig] int GetValue(ref PropertyKey key, out PropVariant value);
    }

    [StructLayout(LayoutKind.Sequential)]
    private readonly struct PropertyKey(Guid format, uint propertyId)
    {
        public readonly Guid Format = format;
        public readonly uint PropertyId = propertyId;
    }

    // The PROPVARIANT union includes two pointer-width fields (24 bytes on x64, 16 on x86).
    [StructLayout(LayoutKind.Sequential)]
    private struct PropVariant
    {
        public ushort Type;
        public ushort Reserved1;
        public ushort Reserved2;
        public ushort Reserved3;
        public nint Pointer;
        public nint UnionRemainder;
    }
}
