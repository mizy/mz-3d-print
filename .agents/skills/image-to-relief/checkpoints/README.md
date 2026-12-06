# Native 单图浮雕基线
随本机网页发布的两个小型 Safetensors 文件是本项目原有实验权重，不包含原图或训练网格。粗形为 intuition-relief-v1（900 步，seed 7321），局部为 intuition-native-detail-v2（680 步，seed 4309）；细节权重的元数据绑定粗形文件的 SHA-256。实现与训练入口见本 skill 的 references/。纹路和人物的现有留出模型未参与训练。
这是一条可复跑的基线，不表示对真实原图有毫米级测量能力；独立校准中的凹槽深度仍未达标。
