// Host model of the fields used by the platform client. The real Mach ABI
// is checked separately by static_assert when XNU builds the patch.
#include <cassert>
#include <cstdint>
#include <cstring>

using kern_return_t = int;
using OSObjectRef = uint64_t;
struct mach_msg_port_descriptor_t { unsigned pad[3], type; };
struct mach_msg_ool_descriptor_t { void *address; unsigned type, copy; };
struct mach_msg_max_trailer_t { unsigned data[17]; };
struct IORPCMessageMach {
    struct { unsigned other[6], msgh_id, msgh_size; } msgh;
    struct { unsigned msgh_descriptor_count; } msgh_body;
};
#pragma pack(push, 4)
struct IORPCMessage { uint64_t msgid, flags, objectRefs; };
#pragma pack(pop)
struct IORPC {
    IORPCMessageMach *message, *reply;
    uint32_t sendSize, replySize;
    IORPCMessage *kernelContent;
};
constexpr int MACH_MSG_PORT_DESCRIPTOR = 0, MACH_MSG_OOL_DESCRIPTOR = 1, MACH_MSG_VIRTUAL_COPY = 1;
constexpr int kIORPCVersion190615 = 0x4da2b68c;
constexpr int kIOReturnSuccess = 0, kIOReturnIPCError = 2, kIOReturnBadArgument = 3;
struct OSObject {
    virtual ~OSObject() = default;
    bool dropped = false;
    void release() { dropped = true; }
};
struct OSString : OSObject {};
struct OSDictionary : OSObject {};
struct IOService : OSObject { int Invoke(IORPC); };
using OSDispatchMethod = int (*)(IOService *, IORPC);
#define OSDynamicCast(t, v) dynamic_cast<t *>(v)
#include "adapter.inc"

enum Case { Normal, TransportError, Size, Descriptors, ID, Count, WrongType, Super };
static Case mode;
static OSString name;
static OSDictionary input, result;

static int dispatch(IOService *service, IORPC rpc) {
    assert(rpc.sendSize == 140 && rpc.replySize == 152);
    assert(rpc.message->msgh_body.msgh_descriptor_count == 3);
    assert(rpc.kernelContent->objectRefs == 3 && rpc.kernelContent->flags == 0x100);
    assert(rpc.kernelContent->msgid == 0xbf66f4287c60ef85ULL);
    uintptr_t refs[3];
    std::memcpy(refs, (char *)rpc.kernelContent + 24, sizeof(refs));
    assert(refs[0] == (uintptr_t)service && refs[1] == (uintptr_t)&name && refs[2] == (uintptr_t)&input);
    assert(*((char *)rpc.kernelContent + 48) == 1);
    if (mode == TransportError) return 9;
    auto reply = rpc.reply;
    auto id = rpc.kernelContent->msgid;
    reply->msgh.msgh_size = mode == Size ? 83 : 84;
    reply->msgh_body.msgh_descriptor_count = mode == Descriptors ? 0 : 1;
    IORPCMessage msg = {id + (mode == ID), 0, mode == Count ? 2u : 1u};
    std::memcpy((char *)reply + 52, &msg, sizeof(msg));
    OSObject *object = mode == WrongType ? static_cast<OSObject *>(&name) : &result;
    std::memcpy((char *)reply + 76, &object, sizeof(object));
    return 0;
}

int IOService::Invoke(IORPC rpc) {
    assert(mode != Super);
    return dispatch(this, rpc);
}

int main() {
    IOService service;
    const int expected[] = {0, 9, 2, 2, 2, 2, 3, 0};
    for (int i = Normal; i <= Super; ++i) {
        mode = static_cast<Case>(i);
        OSDictionary *out = nullptr;
        int ret = shennong_call_platform_function(&service, &name, true, &input, &out,
                                                  mode == Super ? dispatch : nullptr);
        assert(ret == expected[i]);
        assert(out == (!ret ? &result : nullptr));
    }
    assert(name.dropped);
}
