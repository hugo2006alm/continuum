/* SPDX-License-Identifier: GPL-3.0-only */
#include <bluetooth/bluetooth.h>
#include <bluetooth/l2cap.h>
#include <errno.h>
#include <poll.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>

enum { psm = 0x1001 };

static int fail(const char *operation)
{
    int error = errno;
    fprintf(stderr, "%s errno=%d (%s)\n", operation, error, strerror(error));
    return 1;
}

static int parse_address(const char *text, bdaddr_t *address)
{
    return bachk(text) == 0 && str2ba(text, address) == 0 &&
           bacmp(address, BDADDR_ANY) != 0;
}

static int inspect_channel(int fd, int listening)
{
    struct bt_security security = {0};
    socklen_t length = sizeof(security);
    if (getsockopt(fd, SOL_BLUETOOTH, BT_SECURITY, &security, &length) < 0)
        return fail("getsockopt BT_SECURITY");
    if (length != sizeof(security)) {
        fprintf(stderr, "unexpected BT_SECURITY size\n");
        return 1;
    }
    printf("link_security_level=%u encryption_key_size=%u\n",
           (unsigned)security.level, (unsigned)security.key_size);
    if (security.level < BT_SECURITY_HIGH || security.key_size == 0) {
        fprintf(stderr, "required link security unverified\n");
        return 1;
    }

    struct l2cap_conninfo connection = {0};
    length = sizeof(connection);
    if (getsockopt(fd, SOL_L2CAP, L2CAP_CONNINFO, &connection, &length) < 0)
        return fail("getsockopt L2CAP_CONNINFO");
    if (length != sizeof(connection)) {
        fprintf(stderr, "unexpected L2CAP_CONNINFO size\n");
        return 1;
    }
    printf("acl_handle=0x%04x\n", (unsigned)connection.hci_handle);

    struct pollfd channel = {.fd = fd, .events = POLLIN};
    int ready = poll(&channel, 1, listening ? 20000 : 2000);
    if (ready < 0)
        return fail("poll channel");
    printf("channel_poll=%d revents=0x%x\n", ready, (unsigned)channel.revents);
    return 0;
}

static int run(int fd, int listening, struct sockaddr_l2 *local,
               const struct sockaddr_l2 *peer)
{
    const struct bt_security security = {.level = BT_SECURITY_HIGH};
    if (setsockopt(fd, SOL_BLUETOOTH, BT_SECURITY, &security, sizeof(security)) < 0)
        return fail("setsockopt BT_SECURITY_HIGH");
    if (bind(fd, (const struct sockaddr *)local, sizeof(*local)) < 0)
        return fail("bind");
    if (!listening) {
        puts("connect_start psm=0x1001");
        if (connect(fd, (const struct sockaddr *)peer, sizeof(*peer)) < 0)
            return fail("connect");
        puts("connect_complete");
        return inspect_channel(fd, 0);
    }

    if (listen(fd, 1) < 0)
        return fail("listen");
    puts("listener_ready psm=0x1001 required_security=HIGH");
    struct sockaddr_l2 remote = {0};
    socklen_t length = sizeof(remote);
    int client = accept(fd, (struct sockaddr *)&remote, &length);
    if (client < 0)
        return fail("accept");
    int result = 1;
    if (length != sizeof(remote) || remote.l2_bdaddr_type != BDADDR_BREDR ||
        bacmp(&remote.l2_bdaddr, &peer->l2_bdaddr) != 0) {
        fprintf(stderr, "unexpected peer, closing channel\n");
    } else {
        puts("accepted_expected_peer");
        result = inspect_channel(client, 1);
    }
    if (close(client) < 0)
        return fail("close accepted socket");
    puts("accepted_socket_closed");
    return result;
}

int main(int argc, char **argv)
{
    struct sockaddr_l2 local = {.l2_family = AF_BLUETOOTH, .l2_bdaddr_type = BDADDR_BREDR};
    struct sockaddr_l2 peer = local;
    if (argc != 4 || (strcmp(argv[1], "listen") != 0 && strcmp(argv[1], "connect") != 0) ||
        !parse_address(argv[2], &local.l2_bdaddr) || !parse_address(argv[3], &peer.l2_bdaddr) ||
        bacmp(&local.l2_bdaddr, &peer.l2_bdaddr) == 0) {
        fprintf(stderr, "Usage: %s listen|connect LOCAL_BDADDR APPROVED_PEER_BDADDR\n", argv[0]);
        return 2;
    }
    setvbuf(stdout, NULL, _IOLBF, 0);
    int listening = strcmp(argv[1], "listen") == 0;
    if (listening)
        local.l2_psm = htobs(psm);
    peer.l2_psm = htobs(psm);
    int fd = socket(AF_BLUETOOTH, SOCK_SEQPACKET, BTPROTO_L2CAP);
    if (fd < 0)
        return fail("socket");
    int result = run(fd, listening, &local, &peer);
    if (close(fd) < 0)
        return fail("close socket");
    puts("socket_closed application_bytes_sent=0");
    return result;
}
