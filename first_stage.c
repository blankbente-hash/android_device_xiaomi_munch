// SPDX-License-Identifier: Apache-2.0
// POCO F4 Android 17 trial. Never open any UFS partition for writing.
#define _GNU_SOURCE
#include "trial_serial.h"
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <grp.h>
#include <inttypes.h>
#include <linux/dm-ioctl.h>
#include <linux/fs.h>
#include <linux/reboot.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mount.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/sysmacros.h>
#include <time.h>
#include <unistd.h>

struct region { const char *name; uint64_t start, length; };
#include "layout.h"

static int logfd = -1;
static void note(const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    char line[512];
    vsnprintf(line, sizeof(line), fmt, ap);
    va_end(ap);
    dprintf(logfd, "<5>munch-init: %s\n", line);
}
static _Noreturn void fail(const char *what) {
    int err = errno;
    note("ABORT %s (%d %s)", what, err, strerror(err));
    sleep(4);
    syscall(SYS_reboot, LINUX_REBOOT_MAGIC1, LINUX_REBOOT_MAGIC2,
            LINUX_REBOOT_CMD_RESTART2, "bootloader");
    for (;;) pause();
}
#define CHECK(expr) do { if ((expr) < 0) fail(#expr); } while (0)
static void require(int ok, const char *what) {
    if (!ok) { errno = EINVAL; fail(what); }
}
static void dir(const char *path) {
    if (mkdir(path, 0755) && errno != EEXIST) fail(path);
}
static void put(const char *path, const char *s) {
    int fd = open(path, O_WRONLY|O_CLOEXEC);
    if (fd < 0 || write(fd, s, strlen(s)) != (ssize_t)strlen(s)) fail(path);
    close(fd);
}
static int get(const char *path, char *buf, size_t n) {
    int fd = open(path, O_RDONLY|O_CLOEXEC);
    if (fd < 0) return -1;
    ssize_t r = read(fd, buf, n-1);
    close(fd);
    if (r < 0) return -1;
    buf[r] = 0;
    return 0;
}
static void usb_console(void) {
    CHECK(mount("configfs", "/config", "configfs", MS_NOSUID|MS_NODEV|MS_NOEXEC, NULL));
    dir("/config/usb_gadget/trial");
    CHECK(chdir("/config/usb_gadget/trial"));
    put("idVendor", "0x18d1");
    put("idProduct", "0x4ee7");
    dir("strings/0x409");
    put("strings/0x409/serialnumber", MUNCH_SERIAL);
    put("strings/0x409/manufacturer", "Munch lab");
    put("strings/0x409/product", "Android 17 trial console");
    dir("configs/c.1");
    put("configs/c.1/MaxPower", "500");
    dir("functions/gser.usb0");
    CHECK(symlink("/config/usb_gadget/trial/functions/gser.usb0", "configs/c.1/console"));
    for (int n = 0; n < 150 && access("/sys/class/udc/a600000.usb", F_OK); n++)
        usleep(50000);
    put("UDC", "a600000.usb");
    CHECK(chdir("/"));
    sleep(3);
    note("USB console online");
}
static void check_block(int fd, int ro, uint64_t size) {
    int actual = -1;
    uint64_t bytes = 0;
    CHECK(ioctl(fd, BLKROGET, &actual));
    CHECK(ioctl(fd, BLKGETSIZE64, &bytes));
    require(actual == ro && bytes == size, "block protection or capacity mismatch");
}
static dev_t locate_super(void) {
    char path[256], buf[2048];
    for (int retry = 0; retry < 40; retry++) {
        DIR *dp = opendir("/sys/class/block");
        if (!dp) fail("block sysfs");
        struct dirent *ent;
        while ((ent = readdir(dp))) {
            if (strncmp(ent->d_name,"sd",2)) continue;
            snprintf(path,sizeof(path),"/sys/class/block/%.32s/uevent",ent->d_name);
            if (get(path,buf,sizeof(buf)) || !strstr(buf,"\nPARTNAME=super\n")) continue;
            unsigned maj, min;
            require(sscanf(buf,"MAJOR=%u\nMINOR=%u",&maj,&min)==2,"super dev");
            closedir(dp);
            dev_t dev = makedev(maj,min);
            CHECK(mknod("/dev/super-ro", S_IFBLK|0400, dev));
            int fd = open("/dev/super-ro", O_RDONLY|O_CLOEXEC);
            CHECK(fd);
            check_block(fd, 1, SUPER_SIZE);
            close(fd);
            note("super %u:%u verified read-only",maj,min);
            return dev;
        }
        closedir(dp);
        usleep(100000);
    }
    fail("super absent");
}
static void dm_init(struct dm_ioctl *io, const char *name, size_t len) {
    memset(io,0,len);
    io->version[0] = DM_VERSION_MAJOR;
    io->data_size = len;
    io->data_start = sizeof(*io);
    io->flags = DM_READONLY_FLAG;
    snprintf(io->name,sizeof(io->name),"%s_b",name);
}
static void system_mount(int ctl, dev_t super, const struct region *r) {
    union { struct dm_ioctl io; char bytes[4096]; } u;
    dm_init(&u.io,r->name,sizeof(u));
    CHECK(ioctl(ctl,DM_DEV_CREATE,&u.io));
    dm_init(&u.io,r->name,sizeof(u));
    u.io.target_count = 1;
    struct dm_target_spec *t = (void *)(u.bytes + u.io.data_start);
    strcpy(t->target_type,"linear");
    t->length = r->length;
    int n = snprintf((char *)(t+1),128,"%u:%u %" PRIu64,major(super),minor(super),r->start);
    t->next = (sizeof(*t) + n + 8) & ~7;
    CHECK(ioctl(ctl,DM_TABLE_LOAD,&u.io));
    dm_init(&u.io,r->name,sizeof(u));
    CHECK(ioctl(ctl,DM_DEV_SUSPEND,&u.io));
    require(u.io.flags & DM_READONLY_FLAG,"dm not read-only");
    char dev[80], dest[80];
    snprintf(dev,sizeof(dev),"/dev/block/dm-%u",minor((dev_t)u.io.dev));
    snprintf(dest,sizeof(dest),"/rom%s%s",strcmp(r->name,"system")?"/":"",
             strcmp(r->name,"system")?r->name:"");
    require(minor((dev_t)u.io.dev) == (unsigned)(r - regions), "dm numbering changed");
    CHECK(mknod(dev,S_IFBLK|0400,(dev_t)u.io.dev));
    int fd = open(dev,O_RDONLY|O_CLOEXEC);
    CHECK(fd);
    check_block(fd,1,r->length*512);
    close(fd);
    if (mount(dev,dest,"ext4",MS_RDONLY|MS_NODEV,"noload")) fail(dest);
    note("%s_b %s mounted ro,noload at %s",r->name,dev,dest);
}
// Host generates only nonzero 4 KiB blocks from blank ext4 filesystems.
static void ramdisk(unsigned idx, const char *dest, unsigned long flags) {
    char path[80], dev[80];
    snprintf(dev,sizeof(dev),"/dev/block/ram%u",idx);
    snprintf(path,sizeof(path),"/ram%u.blocks",idx);
    CHECK(mknod(dev,S_IFBLK|0600,makedev(1,idx)));
    int fd = open(dev,O_WRONLY|O_CLOEXEC);
    CHECK(fd);
    struct stat st;
    CHECK(fstat(fd,&st));
    require(S_ISBLK(st.st_mode) && major(st.st_rdev)==1 && minor(st.st_rdev)==idx,"not brd");
    check_block(fd,0,2147483648ULL);
    FILE *in = fopen(path,"rb");
    if (!in) fail(path);
    uint32_t pos;
    char buf[4096];
    while (fread(&pos,1,sizeof(pos),in)==sizeof(pos)) {
        require(pos < 524288 && fread(buf,1,sizeof(buf),in)==sizeof(buf),"invalid RAM extent");
        if (pwrite(fd,buf,sizeof(buf),(off_t)pos*4096)!=sizeof(buf)) fail("RAM write");
    }
    require(feof(in),"RAM input");
    fclose(in);
    close(fd);
    if (mount(dev,dest,"ext4",MS_NODEV|MS_NOSUID|MS_NOATIME|flags,NULL)) fail(dest);
    // Let ueventd populate the regular device paths after policy load.
    CHECK(unlink(dev));
    note("%s is volatile ext4 on %s",dest,dev);
}
static void same_file(const char *live, const char *reference) {
    int a = open(live, O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
    int b = open(reference, O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
    if (a < 0 || b < 0) fail(live);
    for (;;) {
        char x[4096], y[4096];
        ssize_t n = read(a, x, sizeof(x));
        if (n < 0) fail(live);
        require(n == read(b, y, sizeof(y)) && !memcmp(x, y, (size_t)n), live);
        if (!n) break;
    }
    close(a);
    close(b);
}
static void bind_ro(const char *src, const char *dest) {
    CHECK(mount(src,dest,NULL,MS_BIND,NULL));
    CHECK(mount(NULL,dest,NULL,MS_BIND|MS_REMOUNT|MS_RDONLY|MS_NODEV|MS_NOSUID,NULL));
}
static void tmp(const char *dir, const char *opts, unsigned long flags) {
    if (mount("tmpfs",dir,"tmpfs",MS_NOSUID|MS_NODEV|flags,opts)) fail(dir);
}
static int has_arg(const char *cmd, const char *arg) {
    const size_t len = strlen(arg);
    while (*cmd) {
        cmd += strspn(cmd, " \t\r\n");
        size_t n = strcspn(cmd, " \t\r\n");
        if (n == len && !memcmp(cmd, arg, n)) return 1;
        cmd += n;
    }
    return 0;
}
int main(void) {
    if (getpid() != 1) return 2;
    umask(0);
    dir("/dev"); dir("/proc"); dir("/sys"); dir("/config"); dir("/rom");
    CHECK(mount("tmpfs","/dev","tmpfs",MS_NOSUID,"mode=0755"));
    CHECK(mknod("/dev/kmsg", S_IFCHR|0600,makedev(1,11)));
    CHECK(mknod("/dev/null", S_IFCHR|0666,makedev(1,3)));
    CHECK(mknod("/dev/random", S_IFCHR|0666,makedev(1,8)));
    CHECK(mknod("/dev/urandom", S_IFCHR|0666,makedev(1,9)));
    CHECK(mknod("/dev/ptmx", S_IFCHR|0666,makedev(5,2)));
    CHECK(dup2(open("/dev/null",O_RDWR|O_CLOEXEC),0));
    CHECK(dup2(open("/dev/kmsg",O_WRONLY|O_CLOEXEC),1));
    CHECK(dup2(1,2));
    logfd = 2;
    dir("/dev/pts"); dir("/dev/socket"); dir("/dev/dm-user"); dir("/dev/block");
    CHECK(mount("devpts","/dev/pts","devpts",0,NULL));
    CHECK(mount("proc","/proc","proc",0,"hidepid=2,gid=3009"));
    CHECK(mount("sysfs","/sys","sysfs",0,NULL));
    CHECK(mount("selinuxfs","/sys/fs/selinux","selinuxfs",0,NULL));
    usb_console();
    char data[8192];
    CHECK(get("/proc/cmdline",data,sizeof(data)));
    require(has_arg(data,"androidboot.init_rc=/system/etc/init/hw/init.rc") &&
            has_arg(data,"androidboot.slot_suffix=_a") &&
            has_arg(data,"androidboot.serialno=" MUNCH_SERIAL),"trial requires munch slot A");
    CHECK(chmod("/proc/cmdline",0440));
    chmod("/proc/bootconfig",0440);
    gid_t grp=3009;
    CHECK(setgroups(1,&grp));
    dev_t super=locate_super();
    CHECK(mknod("/dev/device-mapper",S_IFCHR|0600,makedev(10,236)));
    int ctl=open("/dev/device-mapper",O_RDWR|O_CLOEXEC);
    CHECK(ctl);
    for (unsigned i=0;i<sizeof(regions)/sizeof(regions[0]);i++)
        system_mount(ctl,super,&regions[i]);
    close(ctl);
    ramdisk(0,"/rom/data",0);
    ramdisk(1,"/rom/metadata",MS_NOEXEC);
    dir("/dev/trial");
    ramdisk(2,"/dev/trial",MS_RDONLY|MS_NOEXEC);
    same_file("/rom/product/etc/build.prop", "/dev/trial/original.prop");
    same_file("/rom/vendor/etc/selinux/vendor_service_contexts", "/dev/trial/original.contexts");
    same_file("/rom/odm/etc/selinux/precompiled_sepolicy", "/dev/trial/original.policy");
    // Use the ROM's own split-policy compiler for the additional Gatekeeper client.
    bind_ro("/dev/trial/policy","/rom/odm/etc/selinux");
    bind_ro("/dev/trial/build.prop","/rom/product/etc/build.prop");
    // Add a missing /vendor/apex directory without writing to vendor_b.
    // Keep the APEX files on a direct ext4 mount for loopback and SELinux.
    CHECK(mount("overlay", "/rom/vendor", "overlay", MS_RDONLY|MS_NODEV,
                "lowerdir=/dev/trial/vendor:/rom/vendor"));
    // Verify access through Android's effective vendor mount, including mount flags.
    const char *allocator = "/bin/hw/android.hardware.graphics.allocator-service.minigbm";
    char path[256];
    snprintf(path, sizeof(path), "/dev/trial/vendor%s", allocator);
    if (access(path, F_OK) == 0) {
        snprintf(path, sizeof(path), "/rom/vendor%s", allocator);
        CHECK(access(path, X_OK));
        note("minigbm allocator executable through vendor overlay");
        // The ROM's vendor init directory is masked. Only advertise the HAL
        // fragments staged for this trial, never the unstarted stock services.
        bind_ro("/dev/trial/vendor/etc/vintf/manifest","/rom/vendor/etc/vintf/manifest");
        note("using RAM-only vendor HAL fragments");
        // PenguinOS init sets ro.boot.product.hardware.sku=nfc on global munch,
        // which loads ODM NFC/SE features and manifest_nfc.xml without their HALs.
        bind_ro("/dev/trial/empty","/rom/odm/etc/permissions/sku_nfc");
        bind_ro("/dev/trial/empty","/rom/odm/etc/vintf");
        note("masking unstarted ODM NFC/SE declarations");
        CHECK(access("/rom/vendor/bin/hw/android.hardware.health-service.qti", X_OK));
        CHECK(access("/rom/vendor/bin/hw/android.hardware.audio.service", X_OK));
        CHECK(access("/rom/vendor/lib/hw/audio.primary.default.so", R_OK));
        CHECK(access("/rom/vendor/bin/hw/wpa_supplicant", X_OK));
        CHECK(access("/rom/vendor/bin/hw/android.hardware.bluetooth-service.default", X_OK));
        CHECK(access("/rom/vendor/bin/hw/android.hardware.camera.provider@2.4-service_64", X_OK));
        CHECK(access("/rom/vendor/lib64/hw/camera.munch.so", R_OK));
        const char *supplies[] = {"/sys/class/power_supply/bq27z561-0",
                                  "/sys/class/power_supply/pm8150b-usb",
                                  "/sys/class/power_supply/tcpm-source-psy-c440000.spmi:pmic@2:typec@1500"};
        for (unsigned i = 0; i < sizeof(supplies) / sizeof(supplies[0]); ++i) {
            char *resolved = realpath(supplies[i], NULL);
            note("power supply %s -> %s", supplies[i], resolved ? resolved : "missing");
            free(resolved);
        }
        DIR *wd = opendir("/sys/class/wakeup");
        if (wd) {
            struct dirent *de;
            unsigned count = 0;
            while ((de = readdir(wd)) && count < 32) {
                if (de->d_name[0] == '.') continue;
                char wpath[160];
                snprintf(wpath, sizeof(wpath), "/sys/class/wakeup/%s", de->d_name);
                char *resolved = realpath(wpath, NULL);
                if (resolved) {
                    note("wakeup %s -> %s", de->d_name, resolved);
                    free(resolved);
                    ++count;
                }
            }
            closedir(wd);
        }
        DIR *nd = opendir("/sys/class/net");
        if (nd) {
            struct dirent *de;
            while ((de = readdir(nd))) {
                if (de->d_name[0] == '.') continue;
                char npath[160];
                snprintf(npath, sizeof(npath), "/sys/class/net/%s", de->d_name);
                char *resolved = realpath(npath, NULL);
                note("net %s -> %s", de->d_name, resolved ? resolved : "missing");
                free(resolved);
            }
            closedir(nd);
        }
        DIR *vd = opendir("/sys/class/video4linux");
        if (vd) {
            struct dirent *de;
            while ((de = readdir(vd))) {
                if (de->d_name[0] == '.') continue;
                char vpath[160], vname[96];
                snprintf(vpath, sizeof(vpath), "/sys/class/video4linux/%s/name", de->d_name);
                if (get(vpath, vname, sizeof(vname)) >= 0) {
                    vname[strcspn(vname, "\r\n")] = 0;
                    if (!strncmp(vname, "ov8856", 6) || !strncmp(vname, "imx596", 6) ||
                        !strcmp(vname, "msm_vfe0_video0"))
                        note("v4l2 %s -> %s", de->d_name, vname);
                }
            }
            closedir(vd);
        }
        DIR *md = opendir("/sys/bus/media/devices");
        if (md) {
            struct dirent *de;
            while ((de = readdir(md))) {
                if (de->d_name[0] == '.') continue;
                char mpath[160], model[96];
                snprintf(mpath, sizeof(mpath), "/sys/bus/media/devices/%s/model", de->d_name);
                if (get(mpath, model, sizeof(model)) >= 0) {
                    model[strcspn(model, "\r\n")] = 0;
                    note("media %s -> %s", de->d_name, model);
                }
            }
            closedir(md);
        }
    }
    bind_ro("/dev/trial/vendor/apex","/rom/vendor/apex");
    bind_ro("/dev/trial/vendor_service_contexts","/rom/vendor/etc/selinux/vendor_service_contexts");
    bind_ro("/dev/trial/manifest.xml","/rom/vendor/etc/vintf/manifest.xml");
    note("Path A RAM vendor active with software KeyMint and Gatekeeper");
    bind_ro("/dev/trial/init.rc","/rom/system/etc/init/hw/init.rc");
    bind_ro("/dev/trial/fstab.qcom","/rom/vendor/etc/fstab.qcom");
    bind_ro("/dev/trial/empty","/rom/vendor/etc/init");
    tmp("/rom/mnt","mode=0755,uid=0,gid=1000",MS_NOEXEC);
    dir("/rom/mnt/vendor"); dir("/rom/mnt/product");
    tmp("/rom/debug_ramdisk","mode=0755",MS_NOEXEC);
    tmp("/rom/second_stage_resources","mode=0755",0);
    CHECK(mount("/dev","/rom/dev",NULL,MS_MOVE,NULL));
    CHECK(mount("/proc","/rom/proc",NULL,MS_MOVE,NULL));
    CHECK(mount("/sys","/rom/sys",NULL,MS_MOVE,NULL));
    CHECK(mount("/config","/rom/config",NULL,MS_MOVE,NULL));
    CHECK(chdir("/rom"));
    CHECK(mount(".","/",NULL,MS_MOVE,NULL));
    CHECK(chroot("."));
    CHECK(chdir("/"));
    clearenv();
    setenv("PATH","/system/bin:/system/xbin:/vendor/bin",1);
    setenv("FIRST_STAGE_STARTED_AT","0",1);
    setenv("INIT_MODULE_DURATION_MS","0",1);
    note("executing PenguinOS /system/bin/init selinux_setup");
    put("/proc/sys/kernel/printk_ratelimit_burst", "32\n");
    execl("/system/bin/init","/system/bin/init","selinux_setup",NULL);
    fail("exec Android init");
}
