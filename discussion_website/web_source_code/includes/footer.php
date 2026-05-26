<!-- <footer class="site-footer" aria-label="Site utilities"> 
    <button type="button" class="footer-link">Manage cookies or opt out</button>
    <button type="button" class="help-btn" aria-label="Help">?</button> 
</footer> -->
<script src="assets/js/main.js"></script>
<?php if (!empty($extraScripts)): ?>
    <?php foreach ($extraScripts as $script): ?>
        <script src="<?= e($script) ?>"></script>
    <?php endforeach; ?>
<?php endif; ?>
</body>
</html>
