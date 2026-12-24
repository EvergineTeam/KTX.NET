using System;
using Evergine.Bindings.KTX;

unsafe
{
    Console.WriteLine(new string((sbyte*)KTX.ktxErrorString(ktx_error_code_e.KTX_SUCCESS)));
}
