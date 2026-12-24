using System;
using Evergine.Bindings.KTX;
using static Evergine.Bindings.KTX.KTX;

unsafe
{
    const uint Size = 4;
    var pixels = new byte[Size * Size * 4];
    for (int i = 0; i < pixels.Length; i++)
    {
        pixels[i] = (byte)(i * 7);
    }

    var createInfo = new ktxTextureCreateInfo
    {
        vkFormat = (uint)VkFormat.R8G8B8A8_UNORM,
        baseWidth = Size,
        baseHeight = Size,
        baseDepth = 1,
        numDimensions = 2,
        numLevels = 1,
        numLayers = 1,
        numFaces = 1,
    };

    ktxTexture2* created;
    Check(ktxTexture2_Create(&createInfo, ktxTextureCreateStorageEnum.KTX_TEXTURE_CREATE_ALLOC_STORAGE, &created), nameof(ktxTexture2_Create));

    fixed (byte* source = pixels)
    {
        Check(ktxTexture_SetImageFromMemory((ktxTexture*)created, 0, 0, 0, source, (UIntPtr)pixels.Length), nameof(ktxTexture_SetImageFromMemory));
    }

    byte* file;
    UIntPtr fileSize;
    Check(ktxTexture_WriteToMemory((ktxTexture*)created, &file, &fileSize), nameof(ktxTexture_WriteToMemory));

    ktxTexture* loaded;
    Check(ktxTexture_CreateFromMemory(file, fileSize, (uint)ktxTextureCreateFlagBits.KTX_TEXTURE_CREATE_LOAD_IMAGE_DATA_BIT, &loaded), nameof(ktxTexture_CreateFromMemory));

    Check(ktxTexture_GetImageOffset(loaded, 0, 0, 0, out UIntPtr offset), nameof(ktxTexture_GetImageOffset));
    if ((uint)ktxTexture_GetImageSize(loaded, 0) != pixels.Length)
    {
        throw new Exception($"Image size is {ktxTexture_GetImageSize(loaded, 0)}, expected {pixels.Length}.");
    }

    if (!new ReadOnlySpan<byte>(loaded->pData + (uint)offset, pixels.Length).SequenceEqual(pixels))
    {
        throw new Exception("The pixels read back differ from the pixels written.");
    }

    int levels = 0;
    Check(ktxTexture_IterateLevels(loaded, (miplevel, face, width, height, depth, faceLodSize, levelPixels, userdata) => { levels++; return ktx_error_code_e.KTX_SUCCESS; }, null), nameof(ktxTexture_IterateLevels));
    if (levels != 1)
    {
        throw new Exception($"Iterated {levels} levels, expected 1.");
    }

    ktxTexture_Destroy(loaded);
    ktxTexture_Destroy((ktxTexture*)created);
    Console.WriteLine("Round trip passed.");
}

static void Check(ktx_error_code_e result, string call)
{
    if (result != ktx_error_code_e.KTX_SUCCESS)
    {
        throw new Exception($"{call} returned {result}.");
    }
}
