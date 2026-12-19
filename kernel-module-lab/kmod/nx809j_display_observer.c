// SPDX-License-Identifier: GPL-2.0-only
/*
 * Diagnostic observer for the NX809J display path.
 * No panel data, timings, registers or device trees are changed.
 * Probes are disabled unless observe=1 is supplied at module load.
 */
#include <linux/atomic.h>
#include <linux/errno.h>
#include <linux/init.h>
#include <linux/kernel.h>
#include <linux/kprobes.h>
#include <linux/mm.h>
#include <linux/module.h>
#include <linux/string.h>
#include <linux/utsname.h>
#include <linux/ptrace.h>

#ifndef NX809J_EXPECTED_RELEASE
#error "Set NX809J_EXPECTED_RELEASE in the build configuration"
#endif

static bool observe;
module_param(observe, bool, 0400);
MODULE_PARM_DESC(observe, "Enable diagnostic return probes; default false");

struct observer_probe {
	const char *name;
	struct kretprobe rp;
	atomic64_t calls;
	atomic64_t failures;
	atomic_t last_rc;
	bool registered;
};

static int observer_return(struct kretprobe_instance *instance,
			   struct pt_regs *regs);

#define OBSERVER_PROBE(symbol) {					\
	.name = #symbol,						\
	.rp = {							\
		.kp = { .symbol_name = "msm_drm:" #symbol },	\
		.handler = observer_return,			\
		.maxactive = 64,					\
	},								\
	.calls = ATOMIC64_INIT(0),					\
	.failures = ATOMIC64_INIT(0),					\
	.last_rc = ATOMIC_INIT(0),					\
}

static struct observer_probe probes[] = {
	OBSERVER_PROBE(dsi_display_find_mode),
	OBSERVER_PROBE(dsi_display_validate_mode),
	OBSERVER_PROBE(dsi_display_set_mode),
	OBSERVER_PROBE(dsi_panel_switch),
	OBSERVER_PROBE(dsi_panel_post_switch),
};

static int observer_return(struct kretprobe_instance *instance,
			   struct pt_regs *regs)
{
	struct kretprobe *rp = get_kretprobe(instance);
	struct observer_probe *probe = container_of(rp, struct observer_probe, rp);
	int rc = (int)regs_return_value(regs);

	atomic64_inc(&probe->calls);
	atomic_set(&probe->last_rc, rc);
	if (rc < 0)
		atomic64_inc(&probe->failures);
	return 0;
}
NOKPROBE_SYMBOL(observer_return);

static int get_stats(char *buf, const struct kernel_param *kp)
{
	size_t i;
	int len = 0;

	for (i = 0; i < ARRAY_SIZE(probes) && len < PAGE_SIZE; i++) {
		struct observer_probe *probe = &probes[i];

		len += scnprintf(buf + len, PAGE_SIZE - len,
				 "%s registered=%u calls=%lld failures=%lld last_rc=%d missed=%d\n",
				 probe->name, probe->registered,
				 atomic64_read(&probe->calls),
				 atomic64_read(&probe->failures),
				 atomic_read(&probe->last_rc),
				 READ_ONCE(probe->rp.nmissed));
	}
	return len;
}

static const struct kernel_param_ops stats_ops = {
	.get = get_stats,
};
module_param_cb(stats, &stats_ops, NULL, 0444);
MODULE_PARM_DESC(stats, "Return-probe counters and missed instances");

static void unregister_probes(size_t count)
{
	while (count) {
		struct observer_probe *probe = &probes[--count];

		if (probe->registered) {
			unregister_kretprobe(&probe->rp);
			probe->registered = false;
		}
	}
}

static int __init observer_init(void)
{
	size_t i;
	int rc;

	if (strcmp(utsname()->release, NX809J_EXPECTED_RELEASE)) {
		pr_err("nx809j_observer: kernel release mismatch\n");
		return -EINVAL;
	}
	if (!observe) {
		pr_info("nx809j_observer: passive mode, no probes registered\n");
		return 0;
	}
	for (i = 0; i < ARRAY_SIZE(probes); i++) {
		rc = register_kretprobe(&probes[i].rp);
		if (rc) {
			pr_err("nx809j_observer: %s registration failed: %d\n",
			       probes[i].name, rc);
			unregister_probes(i);
			return rc;
		}
		probes[i].registered = true;
	}
	pr_info("nx809j_observer: diagnostic return probes registered\n");
	return 0;
}

static void __exit observer_exit(void)
{
	unregister_probes(ARRAY_SIZE(probes));
}

module_init(observer_init);
module_exit(observer_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("NX809J read-only display path observer");
MODULE_VERSION("0.2.0");
