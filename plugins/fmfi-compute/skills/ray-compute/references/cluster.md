# Set up a personal cluster

1. Open [Compute Hub → Ray Compute](https://hub.c.dai.fmph.uniba.sk/compute).
2. Sign in with the platform account.
3. Select **Personal** in the allocation selector.
4. Review the worker settings and quota preview.
5. Select **Provision / Reconfigure**.
6. Wait for the cluster status to show **Ready**.

If a different allocation has an active cluster, use Compute Hub to resolve the context before provisioning. Changing context requires the active cluster to stop. Stopping a cluster ends its active jobs.

## Choose a worker shape

- Set CPU and memory per worker. Use the preview to see how many workers fit under the current quota, including the head reservation.
- For a CPU-only cluster, set **GPU type / worker** to **None (CPU only)** when the option is available. Leave the job driver's GPU request blank and omit GPU requests from tasks and actors.
- For a GPU cluster, set GPU device slots per worker. Choose **Any available model** or a specific model, then select a fraction of a card or an exact amount of GPU memory.
- Use the live quota and model inventory. Pending capacity can delay workers even when the shape fits the quota.
- Choose an image from the Worker image catalog. Use an image with the workload's required PyTorch and CUDA stack. Changing the image restarts workers.
- Set driver resources separately in the job. Ray tasks and actors request their own resources in code. For a CPU smoke job, omit GPU requests.

Ray can accept pure-Python dependencies through a job runtime environment. A pip environment can hide packages from the worker image. For GPU workloads, use a catalog image that already has the required stack and dependencies.

## Connect the assistant

Save the personal cluster address and token from Compute Hub with the [local credential helper](credentials.md). The assistant can then prepare, submit, and inspect jobs in its current session. When the token expires, select **Renew now** in Compute Hub and run the Ray setup command again.
